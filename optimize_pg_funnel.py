from __future__ import annotations

import argparse
import html
import os
import re
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple
from urllib.parse import parse_qsl, quote_plus, urlencode, urlparse, urlunparse

ROOT = Path(__file__).resolve().parent
PUB = ROOT / "public"
PG_HOST = "preventivogiusto.vercel.app"
DEFAULT_SOURCE = "ricambiautocheck"

RE_ANCHOR_OPEN = re.compile(r"<a\b(?:[^\"'>]|\"[^\"]*\"|'[^']*')*>", re.I)
RE_ATTR = re.compile(
    r"(\s+)([A-Za-z_:][A-Za-z0-9_.:-]*)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s\"'=<>`]+))"
)
RE_H1 = re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.I | re.S)

VERTICAL_RULES = (
    (re.compile(r"\b(?:frizion[ei]|volano|spingidisco)\b", re.I), "/preventivo/rifacimento-frizione"),
    (re.compile(r"\b(?:cinghi[ae]|distribuzione|pompa\s+acqua)\b", re.I), "/preventivo/cinghia-distribuzione"),
    (re.compile(r"\b(?:freni|freno|dischi|disco|pastiglie|pastiglia)\b", re.I), "/preventivo/dischi-pastiglie-freni"),
    (re.compile(r"\b(?:turbina|turbine|turbocompressore)\b", re.I), "/preventivo/sostituzione-turbina"),
)
FALLBACK_VERTICAL = "/preventivo/tagliando-completo"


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


def pick_vertical(rel_path: str, h1_text: str) -> str:
    rel_norm = re.sub(r"[-_/]+", " ", rel_path.lower())
    for rx, target in VERTICAL_RULES:
        if rx.search(rel_norm):
            return target
    h1_norm = re.sub(r"[-_/]+", " ", (h1_text or "").lower())
    for rx, target in VERTICAL_RULES:
        if rx.search(h1_norm):
            return target
    return FALLBACK_VERTICAL


def build_campaign(prefix: str, rel_path: str) -> str:
    p = rel_path.strip("/")
    p = re.sub(r"(?:^|/)index\.html$", "", p)
    p = re.sub(r"\.html$", "", p)
    if not p:
        p = "home"
    slug = re.sub(r"[^a-z0-9-]+", "_", p.lower()).strip("_-") or "home"
    return f"{prefix}_{slug}"[:50].strip("_-")


def extract_h1(html_text: str) -> str:
    m = RE_H1.search(html_text)
    if not m:
        return ""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(m.group(1)))).strip()


def rewrite_html(
    text: str, rel_path: str, default_source: str = DEFAULT_SOURCE
) -> Tuple[str, int, Counter, List[Tuple[str, str]]]:
    h1_text = extract_h1(text)
    changed = 0
    dest_counts: Counter = Counter()
    samples: List[Tuple[str, str]] = []

    def _fix_a(m: re.Match) -> str:
        nonlocal changed
        open_tag = m.group(0)
        attrs = parse_attrs(open_tag)
        href = attrs.get("href", "")
        if not href:
            return open_tag
        pu = urlparse(href)
        if pu.netloc.lower() != PG_HOST:
            return open_tag

        pairs = parse_qsl(pu.query, keep_blank_values=False)
        qmap: Dict[str, str] = {}
        extras: List[Tuple[str, str]] = []
        for k, v in pairs:
            kl = k.lower()
            if kl in ("utm_source", "utm_medium", "utm_campaign"):
                qmap[kl] = v.strip()
            else:
                extras.append((k, v))

        src = qmap.get("utm_source") or default_source
        med = qmap.get("utm_medium") or "cta"
        cur_path = pu.path or "/"

        if med.lower() == "navbar":
            target_path = cur_path
            camp = build_campaign("nav", rel_path)
        else:
            target_path = pick_vertical(rel_path, h1_text) if cur_path in ("", "/") else cur_path
            camp = build_campaign("auto", rel_path)

        new_pairs = [("utm_source", src), ("utm_medium", med), ("utm_campaign", camp)] + extras
        new_href = urlunparse(("https", PG_HOST, target_path, "", urlencode(new_pairs, quote_via=quote_plus), pu.fragment))
        dest_counts[f"{med}:{target_path}"] += 1

        if new_href == href:
            return open_tag
        new_tag = update_anchor_attrs(open_tag, {"href": new_href})
        if new_tag != open_tag:
            changed += 1
            if len(samples) < 6:
                samples.append((href, new_href))
        return new_tag

    return RE_ANCHOR_OPEN.sub(_fix_a, text), changed, dest_counts, samples


def run(pub_dir: Path, check_only: bool = False) -> Tuple[int, str]:
    files_mod = 0
    links_mod = 0
    totals: Counter = Counter()
    shown: List[Tuple[str, str]] = []
    seen_dest = set()
    for fp in sorted(pub_dir.rglob("*.html")):
        if fp.name.startswith("google"):
            continue
        rel = fp.relative_to(pub_dir).as_posix()
        src = fp.read_text(encoding="utf-8", errors="ignore")
        dst, n, cnt, smps = rewrite_html(src, rel)
        totals.update(cnt)
        if n > 0 and dst != src:
            files_mod += 1
            links_mod += n
            for old_u, new_u in smps:
                dp = urlparse(new_u).path
                if dp not in seen_dest and len(shown) < 5:
                    seen_dest.add(dp)
                    shown.append((old_u, new_u))
            if not check_only:
                atomic_write(fp, dst)
    top = ", ".join(f"{k}={v}" for k, v in totals.most_common(6))
    lines = [f"PG_FUNNEL(check={check_only}): files_mod={files_mod} links_mod={links_mod} | {top}"]
    for o, nw in shown:
        lines.append(f"  {o[:46]} => {nw[:72]}")
    rc = 1 if (check_only and files_mod > 0) else 0
    return rc, "\n".join(lines)


class _SelfTests(unittest.TestCase):
    def test_vertical_mapping(self) -> None:
        self.assertEqual(pick_vertical("guida/sostituzione-frizione-fiat-500/index.html", ""), "/preventivo/rifacimento-frizione")
        self.assertEqual(pick_vertical("guida/cinghia-distribuzione-golf/index.html", ""), "/preventivo/cinghia-distribuzione")
        self.assertEqual(pick_vertical("problema/dischi-pastiglie-freni/index.html", ""), "/preventivo/dischi-pastiglie-freni")
        self.assertEqual(pick_vertical("ricambi/turbina-alfa/index.html", ""), "/preventivo/sostituzione-turbina")
        self.assertEqual(pick_vertical("modello/jeep-renegade/index.html", "Ricambi Jeep Renegade"), "/preventivo/tagliando-completo")

    def test_rewrite_and_idempotency(self) -> None:
        doc = (
            '<h1>Guida Dischi e Pastiglie Freni</h1>'
            '<a href="https://preventivogiusto.vercel.app/?utm_source=ricambiautocheck&amp;utm_medium=navbar">Nav</a>'
            '<a href="https://preventivogiusto.vercel.app/?utm_source=ricambiautocheck&amp;utm_medium=box">Box</a>'
            '<a href="https://preventivogiusto.vercel.app/preventivo/rifacimento-frizione?utm_source=ricambiautocheck&amp;utm_medium=box">Keep</a>'
        )
        out1, n1, _, _ = rewrite_html(doc, "guida/sostituzione-jeep-renegade/index.html")
        self.assertEqual(n1, 3)
        self.assertIn("https://preventivogiusto.vercel.app/?utm_source=ricambiautocheck&amp;utm_medium=navbar&amp;utm_campaign=nav_guida_sostituzione-jeep-renegade", out1)
        self.assertIn("/preventivo/dischi-pastiglie-freni?utm_source=ricambiautocheck&amp;utm_medium=box&amp;utm_campaign=auto_guida_sostituzione-jeep-renegade", out1)
        self.assertIn("/preventivo/rifacimento-frizione?utm_source=ricambiautocheck&amp;utm_medium=box&amp;utm_campaign=auto_guida_sostituzione-jeep-renegade", out1)
        self.assertNotIn("sponsored", out1)
        out2, n2, _, _ = rewrite_html(out1, "guida/sostituzione-jeep-renegade/index.html")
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
