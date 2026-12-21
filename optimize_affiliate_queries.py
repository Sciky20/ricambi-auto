from __future__ import annotations

import argparse
import html
import os
import re
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List, Tuple
from urllib.parse import parse_qsl, quote_plus, urlencode, urlparse, urlunparse

ROOT = Path(__file__).resolve().parent
PUB = ROOT / "public"
DEFAULT_TAG = "ricambiauto-21"
REQUIRED_REL = ("nofollow", "sponsored", "noopener")

RE_ANCHOR_OPEN = re.compile(r"<a\b(?:[^\"'>]|\"[^\"]*\"|'[^']*')*>", re.I)
RE_ATTR = re.compile(
    r"(\s+)([A-Za-z_:][A-Za-z0-9_.:-]*)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s\"'=<>`]+))"
)
RE_BAT_WORD = re.compile(r"\bbatteria\b", re.I)
RE_BAT_SPEC = re.compile(r"\b(L[1-6])\s+(\d{2,3}Ah)\s+(\d{3,4}A?)\b", re.I)
RE_SANDERO_DUP = re.compile(r"\b(sandero)\s+e\s+sandero\s+stepway\b", re.I)
RE_ENGINE_PAIR = re.compile(
    r"\b(\d\.\d(?:\s+(?!e\b|o\b|per\b|filtri\b|olio\b|aria\b|abitacolo\b|carburante\b|kit\b|bosch\b|mann\b|L[1-6]\b)[A-Za-z0-9-]+){0,2})"
    r"\s+e\s+"
    r"(\d\.\d(?:\s+(?!e\b|o\b|per\b|filtri\b|olio\b|aria\b|abitacolo\b|carburante\b|kit\b|bosch\b|mann\b|L[1-6]\b)[A-Za-z0-9-]+){0,2})",
    re.I,
)
RE_DROP_ENGINE_PART = re.compile(r"\b(?:spazzole|tergicristallo|filtro\s+abitacolo)\b", re.I)
RE_SINGLE_ENGINE = re.compile(
    r"\s+\b\d\.\d\s+(?:multijet|tce|dci|tdi|tsi|tfsi|t3|hdi|bluehdi|puretech|jtd|jtdm|cdti|gdi|crdi|mhev|eco-g|gpl|firefly|twinair|multiair|vti|sdi|mpi|vtec|skyactiv|hybrid)\b",
    re.I,
)
RE_TRIM_EDGES = re.compile(r"(?:\s+(?:e|o|-|,|/))+$", re.I)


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


def parse_attrs(open_tag: str) -> Dict[str, str]:
    is_self = open_tag.endswith("/>")
    body = open_tag[: -2 if is_self else -1]
    out: Dict[str, str] = {}
    for m in RE_ATTR.finditer(body):
        val = m.group(3) if m.group(3) is not None else (m.group(4) if m.group(4) is not None else m.group(5))
        out[m.group(2).lower()] = html.unescape(val or "")
    return out


def update_anchor_attrs(open_tag: str, updates: Dict[str, str]) -> str:
    updates_l = {k.lower(): (k, v) for k, v in updates.items()}
    seen = set()
    is_self = open_tag.endswith("/>")
    end = "/>" if is_self else ">"
    body = open_tag[: -2 if is_self else -1]

    def _repl(m: re.Match) -> str:
        ws, name = m.group(1), m.group(2)
        nl = name.lower()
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


def clean_amazon_query(raw_q: str) -> str:
    orig = re.sub(r"\s+", " ", (raw_q or "")).strip()
    if not orig:
        return orig
    q = orig
    ql = q.lower()

    # 1) Batterie auto con specifica DIN (es. L3 70Ah 720A): rimuove motori/brand rivali/EFB o AGM
    m_bat = RE_BAT_SPEC.search(q) if RE_BAT_WORD.search(q) else None
    if m_bat:
        grp = m_bat.group(1).upper()
        ah = m_bat.group(2).replace("ah", "Ah").replace("AH", "Ah")
        cca = m_bat.group(3).upper()
        if not cca.endswith("A"):
            cca += "A"
        tech = ""
        if re.search(r"\befb\b", ql):
            tech = "EFB"
        elif re.search(r"\bagm\b", ql):
            tech = "AGM"
        cand = f"batteria auto {grp} {ah} {cca}" + (f" {tech}" if tech else "")
        return cand

    # 2) Lampadine auto: evita di chiedere due brand rivali nella stessa inserzione
    if re.search(r"\blampadin[ea]\b", ql) and re.search(r"\bosram\b", ql) and re.search(r"\bphilips\b", ql):
        q = re.sub(r"\bosram\b|\bphilips\b", " ", q, flags=re.I)

    # 3) Catene neve: evita conflitto AND tra catene, calze e singolo brand
    if re.search(r"\bcatene\s+neve\b", ql) and re.search(r"\bcalze\b", ql):
        q = re.sub(r"\bcalze\b|\bkonig\b", " ", q, flags=re.I)

    # 4) Ripetizione "Sandero e Sandero Stepway III" -> "Sandero III"
    q = RE_SANDERO_DUP.sub(r"\1", q)

    # 5) Coppia motori "1.6 MultiJet e 1.0 T3"
    if RE_DROP_ENGINE_PART.search(q):
        q = RE_ENGINE_PAIR.sub("", q)
        q = RE_SINGLE_ENGINE.sub("", q)
    else:
        q = RE_ENGINE_PAIR.sub(r"\1", q)

    # 6) Pulizia alternativa "EFB o AGM" generica e spazi/bordo
    q = re.sub(r"\bEFB\s+o\s+AGM\b", "EFB", q, flags=re.I)
    q = re.sub(r"\bAGM\s+o\s+EFB\b", "AGM", q, flags=re.I)
    q = re.sub(r"\s+", " ", q).strip()
    q = RE_TRIM_EDGES.sub("", q).strip()

    if len(q.split()) < 2 or len(q) < 8:
        return orig
    return q


def rewrite_html(text: str, default_tag: str = DEFAULT_TAG) -> Tuple[str, int, List[Tuple[str, str]]]:
    changed_links = 0
    samples: List[Tuple[str, str]] = []

    def _fix_a(m: re.Match) -> str:
        nonlocal changed_links
        open_tag = m.group(0)
        attrs = parse_attrs(open_tag)
        if attrs.get("data-aff-kind") == "direct":
            return open_tag
        href = attrs.get("href", "")
        if not href:
            return open_tag
        pu = urlparse(href)
        if pu.netloc.lower() not in ("amazon.it", "www.amazon.it") or not pu.path.rstrip("/").endswith("/s"):
            return open_tag
        pairs = parse_qsl(pu.query, keep_blank_values=False)
        orig_q = next((v for k, v in pairs if k.lower() == "k"), "").strip()
        if not orig_q:
            return open_tag
        new_q = clean_amazon_query(orig_q)
        if new_q == orig_q:
            return open_tag
        new_pairs = []
        has_tag = False
        for pk, pv in pairs:
            if pk.lower() == "k":
                new_pairs.append(("k", new_q))
            elif pk.lower() == "tag":
                new_pairs.append(("tag", pv.strip() or default_tag))
                has_tag = True
            else:
                new_pairs.append((pk, pv))
        if not has_tag:
            new_pairs.append(("tag", default_tag))
        new_href = urlunparse(("https", "www.amazon.it", "/s", "", urlencode(new_pairs, quote_via=quote_plus), pu.fragment))
        updates = {"href": new_href, "rel": merge_rel(attrs.get("rel", ""))}
        new_tag = update_anchor_attrs(open_tag, updates)
        if new_tag != open_tag:
            changed_links += 1
            if len(samples) < 12:
                samples.append((orig_q, new_q))
        return new_tag

    return RE_ANCHOR_OPEN.sub(_fix_a, text), changed_links, samples


def run(pub_dir: Path, check_only: bool = False) -> Tuple[int, str]:
    files_mod = 0
    links_mod = 0
    seen_pairs = set()
    uniq_samples: List[Tuple[str, str]] = []
    for fp in sorted(pub_dir.rglob("*.html")):
        if fp.name.startswith("google"):
            continue
        src = fp.read_text(encoding="utf-8", errors="ignore")
        dst, n, smps = rewrite_html(src)
        if n > 0 and dst != src:
            files_mod += 1
            links_mod += n
            for pair in smps:
                if pair not in seen_pairs and len(uniq_samples) < 8:
                    seen_pairs.add(pair)
                    uniq_samples.append(pair)
            if not check_only:
                atomic_write(fp, dst)
    summary = f"QUERY_OPT(check={check_only}): files_mod={files_mod} links_mod={links_mod}"
    if uniq_samples:
        lines = [summary] + [f"  {a[:52]} => {b[:48]}" for a, b in uniq_samples]
        summary = "\n".join(lines)
    rc = 1 if (check_only and files_mod > 0) else 0
    return rc, summary


class _SelfTests(unittest.TestCase):
    def test_rules(self) -> None:
        self.assertEqual(
            clean_amazon_query("batteria Jeep Renegade 1.6 MultiJet e 1.0 T3 L3 70Ah 720A EFB o AGM"),
            "batteria auto L3 70Ah 720A EFB",
        )
        self.assertEqual(
            clean_amazon_query("batteria varta bosch L2 60Ah 640"),
            "batteria auto L2 60Ah 640A",
        )
        self.assertEqual(
            clean_amazon_query("lampadine auto osram philips H4"),
            "lampadine auto H4",
        )
        self.assertEqual(
            clean_amazon_query("filtro olio Dacia Sandero e Sandero Stepway III"),
            "filtro olio Dacia Sandero III",
        )
        self.assertEqual(
            clean_amazon_query("filtro olio Jeep Renegade 1.6 MultiJet e 1.0 T3"),
            "filtro olio Jeep Renegade 1.6 MultiJet",
        )
        self.assertEqual(
            clean_amazon_query("spazzole tergicristallo bosch aerotwin Jeep Renegade 1.6 MultiJet e 1.0 T3"),
            "spazzole tergicristallo bosch aerotwin Jeep Renegade",
        )
        self.assertEqual(
            clean_amazon_query("catene neve 7mm konig calze omologate"),
            "catene neve 7mm omologate",
        )
        self.assertEqual(
            clean_amazon_query("caricabatteria auto 12V Bosch"),
            "caricabatteria auto 12V Bosch",
        )

    def test_idempotency_and_direct_skip(self) -> None:
        h = (
            '<a href="https://www.amazon.it/s?k=lampadine+auto+osram+philips+H7&amp;tag=ricambiauto-21" rel="noopener">X</a>'
            '<a data-aff-kind="direct" href="https://www.amazon.it/dp/B08XYZ1234?tag=ricambiauto-21">Y</a>'
        )
        out1, n1, _ = rewrite_html(h)
        self.assertEqual(n1, 1)
        self.assertIn("k=lampadine+auto+H7&amp;tag=ricambiauto-21", out1)
        self.assertIn('rel="noopener nofollow sponsored"', out1)
        self.assertIn("B08XYZ1234", out1)
        out2, n2, _ = rewrite_html(out1)
        self.assertEqual((n2, out1), (0, out2))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        res = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromTestCase(_SelfTests))
        return 0 if res.wasSuccessful() else 1
    rc, msg = run(PUB, check_only=args.check)
    print(msg)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
