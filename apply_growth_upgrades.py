from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import parse_qs, quote_plus, urlparse

ROOT = Path(__file__).resolve().parent
PUB = ROOT / "public"
LINKS_FILE = ROOT / "verified_links.json"
SEO_FILE = ROOT / "seo_overrides.json"
DEFAULT_TAG = "ricambiauto-21"
MIN_DESC_LEN = 50
MAX_DESC_LEN = 155
STALE_DAYS = 90
REQUIRED_REL = ("nofollow", "sponsored", "noopener")

RE_META_TAG = re.compile(r"<meta\b(?:[^\"'>]|\"[^\"]*\"|'[^']*')*>", re.I)
RE_META_DESC_NAME = re.compile(r"\bname\s*=\s*[\"']description[\"']", re.I)
RE_CONTENT_ATTR = re.compile(r"(\bcontent\s*=\s*)([\"'])(.*?)\2", re.I | re.S)
RE_ANCHOR_OPEN = re.compile(r"<a\b(?:[^\"'>]|\"[^\"]*\"|'[^']*')*>", re.I)
RE_ATTR = re.compile(
    r"(\s+)([A-Za-z_:][A-Za-z0-9_.:-]*)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s\"'=<>`]+))"
)
RE_ASIN = re.compile(r"^[A-Z0-9]{10}$")
RE_ASIN_PATH = re.compile(r"/(?:dp|gp/product)/([A-Z0-9]{10})(?:[/?#]|$)", re.I)
RE_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
BLOCKED_ASINS = {"0123456789", "1234567890", "B000000000"}
BLOCKED_HOSTS = {"example.com", "www.example.com", "amzn.to", "www.amzn.to"}


class SchemaError(ValueError):
    pass


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def validate_asin(raw_asin: str) -> str:
    asin = (raw_asin or "").strip().upper()
    if not RE_ASIN.match(asin) or len(set(asin)) <= 2 or asin in BLOCKED_ASINS:
        raise SchemaError(f"ASIN non valido o segnaposto: {raw_asin!r}")
    return asin


def normalize_amazon_direct(url_or_asin: str, tag: str = DEFAULT_TAG) -> Tuple[str, str]:
    raw = (url_or_asin or "").strip()
    if not raw:
        raise SchemaError("URL o ASIN Amazon vuoto.")
    if "://" not in raw:
        asin = validate_asin(raw)
        return f"https://www.amazon.it/dp/{asin}?tag={tag}", asin
    pu = urlparse(raw)
    host = pu.netloc.lower()
    if pu.scheme != "https":
        raise SchemaError(f"Schema URL non valido (richiesto https): {raw}")
    if host in BLOCKED_HOSTS:
        raise SchemaError(f"Host non consentito (usa URL completo amazon.it/dp/ASIN): {host}")
    if host not in ("amazon.it", "www.amazon.it"):
        raise SchemaError(f"Host Amazon non supportato per IT: {host}")
    m = RE_ASIN_PATH.search(pu.path)
    if not m:
        raise SchemaError(f"ASIN non trovato nel path Amazon: {pu.path}")
    asin = validate_asin(m.group(1))
    return f"https://www.amazon.it/dp/{asin}?tag={tag}", asin


def normalize_partner_url(raw_url: str) -> str:
    raw = (raw_url or "").strip()
    pu = urlparse(raw)
    host = pu.netloc.lower()
    if pu.scheme != "https" or not host or host in BLOCKED_HOSTS or "amazon." in host:
        raise SchemaError(f"URL partner non valido: {raw}")
    return raw


def amazon_search_url(query: str, tag: str = DEFAULT_TAG) -> str:
    return f"https://www.amazon.it/s?k={quote_plus(query.strip())}&tag={tag}"


def parse_attrs(open_tag: str) -> Dict[str, str]:
    is_self = open_tag.endswith("/>")
    body = open_tag[: -2 if is_self else -1]
    out: Dict[str, str] = {}
    for m in RE_ATTR.finditer(body):
        val = m.group(3) if m.group(3) is not None else (m.group(4) if m.group(4) is not None else m.group(5))
        out[m.group(2).lower()] = html.unescape(val or "")
    return out


def update_anchor_attrs(open_tag: str, updates: Dict[str, str], removals: Optional[Set[str]] = None) -> str:
    removals_l = {k.lower() for k in (removals or set())}
    updates_l = {k.lower(): (k, v) for k, v in updates.items()}
    seen: Set[str] = set()
    is_self = open_tag.endswith("/>")
    end = "/>" if is_self else ">"
    body = open_tag[: -2 if is_self else -1]

    def _repl(m: re.Match) -> str:
        ws, name = m.group(1), m.group(2)
        nl = name.lower()
        if nl in removals_l:
            return ""
        if nl in updates_l:
            seen.add(nl)
            out_name, out_val = updates_l[nl]
            return f'{ws}{out_name}="{html.escape(out_val, quote=True)}"'
        return m.group(0)

    body = RE_ATTR.sub(_repl, body)
    extras = [
        f' {out_name}="{html.escape(out_val, quote=True)}"'
        for nl, (out_name, out_val) in updates_l.items()
        if nl not in seen
    ]
    return body + "".join(extras) + end


def merge_rel(existing: str) -> str:
    tokens = existing.split()
    for tok in REQUIRED_REL:
        if tok not in tokens:
            tokens.append(tok)
    return " ".join(tokens)


def load_verified_links(path: Path) -> Tuple[str, List[dict], List[str]]:
    if not path.is_file():
        return DEFAULT_TAG, [], []
    data = json.loads(path.read_text(encoding="utf-8"))
    tag = str(data.get("affiliate_tag") or DEFAULT_TAG).strip()
    if not re.match(r"^[A-Za-z0-9_-]{3,40}$", tag):
        raise SchemaError(f"affiliate_tag non valido: {tag!r}")
    entries = data.get("entries")
    if not isinstance(entries, list):
        raise SchemaError("verified_links.json: 'entries' deve essere una lista.")
    warnings: List[str] = []
    seen_ids: Set[str] = set()
    today = dt.date.today()
    for idx, e in enumerate(entries):
        if not isinstance(e, dict):
            raise SchemaError(f"Entry #{idx} non e' un oggetto.")
        eid = str(e.get("id") or "").strip()
        if not eid or eid in seen_ids:
            raise SchemaError(f"Entry id mancante o duplicato: {eid!r}")
        seen_ids.add(eid)
        if not isinstance(e.get("pages"), list) or not e["pages"]:
            raise SchemaError(f"Entry {eid}: 'pages' obbligatorio (lista non vuota).")
        if not isinstance(e.get("match_all"), list) or not e["match_all"]:
            raise SchemaError(f"Entry {eid}: 'match_all' obbligatorio (lista non vuota).")
        merchant = str(e.get("merchant") or "amazon").lower()
        if merchant not in ("amazon", "partner"):
            raise SchemaError(f"Entry {eid}: merchant non valido ({merchant}).")
        if e.get("enabled"):
            if merchant == "amazon":
                src = str(e.get("direct_url") or e.get("asin") or "").strip()
                norm_url, asin = normalize_amazon_direct(src, tag)
                e["_resolved_url"] = norm_url
                e["_resolved_asin"] = asin
            else:
                e["_resolved_url"] = normalize_partner_url(str(e.get("direct_url") or ""))
            ver = str(e.get("verified_at") or "").strip()
            if not RE_ISO_DATE.match(ver):
                raise SchemaError(f"Entry {eid}: verified_at richiesto (YYYY-MM-DD).")
            age = (today - dt.date.fromisoformat(ver)).days
            if age > STALE_DAYS:
                warnings.append(f"stale:{eid}({age}gg)")
    return tag, entries, warnings


def load_seo_overrides(path: Path) -> Dict[str, dict]:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    pages = data.get("pages")
    if not isinstance(pages, dict):
        raise SchemaError("seo_overrides.json: 'pages' deve essere un oggetto.")
    for rel, cfg in pages.items():
        if not isinstance(cfg, dict):
            raise SchemaError(f"seo_overrides[{rel}]: oggetto atteso.")
        desc = cfg.get("description")
        if desc is not None:
            if not isinstance(desc, str):
                raise SchemaError(f"seo_overrides[{rel}].description: stringa attesa.")
            if not (MIN_DESC_LEN <= len(desc) <= MAX_DESC_LEN):
                raise SchemaError(
                    f"seo_overrides[{rel}].description lunghezza {len(desc)} fuori [{MIN_DESC_LEN}, {MAX_DESC_LEN}]."
                )
    return pages


def rewrite_meta_description(html_text: str, new_desc: str) -> Tuple[str, bool]:
    if not (MIN_DESC_LEN <= len(new_desc) <= MAX_DESC_LEN):
        raise SchemaError(f"Descrizione fuori range ({len(new_desc)} chars).")
    changed = False
    matched_any = False

    def _fix_meta(m: re.Match) -> str:
        nonlocal changed, matched_any
        tag = m.group(0)
        if not RE_META_DESC_NAME.search(tag):
            return tag
        matched_any = True
        esc = html.escape(new_desc, quote=True)
        if not RE_CONTENT_ATTR.search(tag):
            return tag
        new_tag = RE_CONTENT_ATTR.sub(lambda cm: f'{cm.group(1)}"{esc}"', tag, count=1)
        if new_tag != tag:
            changed = True
        return new_tag

    out = RE_META_TAG.sub(_fix_meta, html_text)
    if not matched_any:
        raise SchemaError("Tag <meta name='description'> non trovato nella pagina.")
    return out, changed


def rewrite_links_in_html(
    html_text: str, rel_page: str, entries: List[dict], tag: str
) -> Tuple[str, int, int]:
    by_id = {e["id"]: e for e in entries}
    page_entries = [e for e in entries if rel_page in e["pages"]]
    upgraded = 0
    reverted = 0

    def _fix_a(m: re.Match) -> str:
        nonlocal upgraded, reverted
        open_tag = m.group(0)
        attrs = parse_attrs(open_tag)
        cur_href = attrs.get("href", "")
        cur_id = attrs.get("data-aff-id", "")

        if cur_id and cur_id in by_id:
            entry = by_id[cur_id]
            if entry.get("enabled"):
                target_url = entry["_resolved_url"]
                updates = {
                    "href": target_url,
                    "rel": merge_rel(attrs.get("rel", "")),
                    "data-aff-id": entry["id"],
                    "data-aff-kind": "direct",
                    "data-aff-slot": str(entry.get("slot") or entry["id"]),
                }
                new_tag = update_anchor_attrs(open_tag, updates)
                if new_tag != open_tag:
                    upgraded += 1
                return new_tag
            orig_q = attrs.get("data-aff-orig-q", "")
            if orig_q:
                updates = {"href": amazon_search_url(orig_q, tag)}
                removals = {"data-aff-id", "data-aff-kind", "data-aff-slot", "data-aff-orig-q"}
                new_tag = update_anchor_attrs(open_tag, updates, removals)
                if new_tag != open_tag:
                    reverted += 1
                return new_tag
            return open_tag

        if not page_entries or not cur_href:
            return open_tag
        pu = urlparse(cur_href)
        if pu.netloc.lower() not in ("amazon.it", "www.amazon.it") or not pu.path.rstrip("/").endswith("/s"):
            return open_tag
        q = (parse_qs(pu.query).get("k") or [""])[0].strip()
        if not q:
            return open_tag
        q_low = q.lower()
        for entry in page_entries:
            if not entry.get("enabled"):
                continue
            m_all = [str(s).lower() for s in entry["match_all"]]
            m_none = [str(s).lower() for s in entry.get("match_none", [])]
            if all(s in q_low for s in m_all) and not any(s in q_low for s in m_none):
                updates = {
                    "href": entry["_resolved_url"],
                    "rel": merge_rel(attrs.get("rel", "")),
                    "data-aff-id": entry["id"],
                    "data-aff-kind": "direct",
                    "data-aff-slot": str(entry.get("slot") or entry["id"]),
                    "data-aff-orig-q": q,
                }
                new_tag = update_anchor_attrs(open_tag, updates)
                if new_tag != open_tag:
                    upgraded += 1
                return new_tag
        return open_tag

    return RE_ANCHOR_OPEN.sub(_fix_a, html_text), upgraded, reverted


def run_apply(pub_dir: Path, links_path: Path, seo_path: Path, check_only: bool = False) -> Tuple[int, str]:
    tag, entries, warnings = load_verified_links(links_path)
    seo_pages = load_seo_overrides(seo_path)
    active_entries = sum(1 for e in entries if e.get("enabled"))

    target_rels: Set[str] = set(seo_pages.keys())
    for e in entries:
        target_rels.update(e["pages"])

    files_mod = 0
    desc_mod = 0
    links_up = 0
    links_rev = 0
    missing_pages: List[str] = []

    for rel in sorted(target_rels):
        fp = pub_dir / rel
        if not fp.is_file():
            missing_pages.append(rel)
            continue
        src = fp.read_text(encoding="utf-8")
        dst = src
        if rel in seo_pages and seo_pages[rel].get("description") is not None:
            dst, d_ch = rewrite_meta_description(dst, seo_pages[rel]["description"])
            if d_ch:
                desc_mod += 1
        dst, up, rv = rewrite_links_in_html(dst, rel, entries, tag)
        links_up += up
        links_rev += rv
        if dst != src:
            files_mod += 1
            if not check_only:
                atomic_write(fp, dst)

    long_descs = 0
    for hp in pub_dir.rglob("*.html"):
        if hp.name.startswith("google"):
            continue
        t = hp.read_text(encoding="utf-8", errors="ignore")
        for mt in RE_META_TAG.findall(t):
            if RE_META_DESC_NAME.search(mt):
                cm = RE_CONTENT_ATTR.search(mt)
                if cm and len(html.unescape(cm.group(3))) > MAX_DESC_LEN:
                    long_descs += 1

    msg = (
        f"GROWTH_DONE(check={check_only}): files_mod={files_mod} desc_mod={desc_mod} "
        f"links_up={links_up} links_rev={links_rev} active_skus={active_entries}/{len(entries)} "
        f"site_desc_gt155={long_descs} missing={len(missing_pages)} warn={len(warnings)}"
    )
    if missing_pages:
        msg += f" | MISSING={missing_pages[:4]}"
    if warnings:
        msg += f" | WARN={warnings[:4]}"
    rc = 1 if (missing_pages or (check_only and files_mod > 0)) else 0
    return rc, msg


def cmd_add_link(links_path: Path, entry_id: str, raw_url: str, label: str, merchant: str) -> None:
    data = json.loads(links_path.read_text(encoding="utf-8"))
    tag = str(data.get("affiliate_tag") or DEFAULT_TAG)
    target = next((e for e in data.get("entries", []) if e.get("id") == entry_id), None)
    if not target:
        ids = [e.get("id") for e in data.get("entries", [])]
        raise SchemaError(f"ID '{entry_id}' non trovato. Disponibili: {ids}")
    target["merchant"] = merchant
    if merchant == "amazon":
        norm_url, asin = normalize_amazon_direct(raw_url, tag)
        target["asin"] = asin
        target["direct_url"] = norm_url
    else:
        target["direct_url"] = normalize_partner_url(raw_url)
    if label:
        target["label"] = label.strip()
    target["verified_at"] = dt.date.today().isoformat()
    target["enabled"] = True
    atomic_write(links_path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print(f"UPDATED_SKU: {entry_id} -> {target['direct_url']}")


class _SelfTests(unittest.TestCase):
    def test_amazon_normalization_and_tag(self) -> None:
        u, a = normalize_amazon_direct("https://www.amazon.it/Batteria-Varta/dp/B08XYZ1234/ref=sr_1_1?tag=wrong-21", "ricambiauto-21")
        self.assertEqual(a, "B08XYZ1234")
        self.assertEqual(u, "https://www.amazon.it/dp/B08XYZ1234?tag=ricambiauto-21")
        u2, a2 = normalize_amazon_direct("https://amazon.it/gp/product/B09ABCD789?foo=bar", "ricambiauto-21")
        self.assertEqual((a2, u2), ("B09ABCD789", "https://www.amazon.it/dp/B09ABCD789?tag=ricambiauto-21"))

    def test_reject_dummy_and_shortlinks(self) -> None:
        for bad in ("0000000000", "XXXXXXXXXX", "B000000000", "https://amzn.to/3abc123", "http://www.amazon.it/dp/B08XYZ1234"):
            with self.assertRaises(SchemaError):
                normalize_amazon_direct(bad)

    def test_meta_description_escaping_and_idempotency(self) -> None:
        doc = '<html><head><meta name="description" content="Vecchia descrizione troppo lunga"></head></html>'
        new_d = "Batteria L3 70Ah 720A EFB & AGM per Jeep Renegade 1.6 MultiJet: misure e ricambi compatibili verificati."
        out1, ch1 = rewrite_meta_description(doc, new_d)
        self.assertTrue(ch1)
        self.assertIn("EFB &amp; AGM", out1)
        out2, ch2 = rewrite_meta_description(out1, new_d)
        self.assertFalse(ch2)
        self.assertEqual(out1, out2)
        with self.assertRaises(SchemaError):
            rewrite_meta_description(doc, "a" * 160)

    def test_link_upgrade_idempotency_and_rollback(self) -> None:
        sample = (
            '<a class="btn" href="https://www.amazon.it/s?k=batteria+Jeep+Renegade+1.6+MultiJet&amp;tag=ricambiauto-21" '
            'target="_blank" rel="noopener">Cerca</a>'
        )
        entry = {
            "id": "jr-bat",
            "pages": ["modello/jeep-renegade/index.html"],
            "slot": "batteria",
            "merchant": "amazon",
            "match_all": ["batteria", "jeep renegade"],
            "enabled": True,
            "_resolved_url": "https://www.amazon.it/dp/B08XYZ1234?tag=ricambiauto-21",
        }
        out1, up1, rv1 = rewrite_links_in_html(sample, "modello/jeep-renegade/index.html", [entry], "ricambiauto-21")
        self.assertEqual((up1, rv1), (1, 0))
        self.assertIn('href="https://www.amazon.it/dp/B08XYZ1234?tag=ricambiauto-21"', out1)
        self.assertIn('rel="noopener nofollow sponsored"', out1)
        self.assertIn('data-aff-id="jr-bat"', out1)
        out2, up2, rv2 = rewrite_links_in_html(out1, "modello/jeep-renegade/index.html", [entry], "ricambiauto-21")
        self.assertEqual((up2, rv2, out1), (0, 0, out2))
        entry_off = {**entry, "enabled": False}
        out3, up3, rv3 = rewrite_links_in_html(out2, "modello/jeep-renegade/index.html", [entry_off], "ricambiauto-21")
        self.assertEqual((up3, rv3), (0, 1))
        self.assertIn("https://www.amazon.it/s?k=batteria+Jeep+Renegade+1.6+MultiJet&amp;tag=ricambiauto-21", out3)
        self.assertNotIn("data-aff-id=", out3)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--add-link", action="store_true")
    ap.add_argument("--id", default="")
    ap.add_argument("--url", default="")
    ap.add_argument("--label", default="")
    ap.add_argument("--merchant", default="amazon", choices=("amazon", "partner"))
    args = ap.parse_args()

    if args.self_test:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(_SelfTests)
        res = unittest.TextTestRunner(verbosity=1).run(suite)
        return 0 if res.wasSuccessful() else 1

    if args.add_link:
        cmd_add_link(LINKS_FILE, args.id, args.url, args.label, args.merchant)

    rc, msg = run_apply(PUB, LINKS_FILE, SEO_FILE, check_only=args.check)
    print(msg)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
