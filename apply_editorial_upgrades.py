from __future__ import annotations

import argparse
import os
import re
import tempfile
import unittest
from pathlib import Path
from typing import Tuple

ROOT = Path(__file__).resolve().parent
PUB = ROOT / "public"

RE_NON_TEXT = re.compile(r"(<script\b[^>]*>.*?</script>|<style\b[^>]*>.*?</style>|<[^>]+>)", re.I | re.S)
BRANDS = (
    r"Jeep|Dacia|Fiat|Ford|Volkswagen|Renault|Peugeot|Citro[eë]n|Opel|"
    r"Hyundai|Kia|Nissan|Toyota|Audi|BMW|Mercedes-Benz|Mercedes|Seat|Skoda|"
    r"Volvo|Suzuki|Mazda|Honda|Lancia|Mini|Smart|Cupra|Alfa Romeo"
)
RE_DUP_BRAND_PLAIN = re.compile(rf"\b({BRANDS})\s+\1\b")
RE_DUP_BRAND_TAG = re.compile(rf"(<(?:span|strong|b|em)\b[^>]*>\s*({BRANDS})\s*</(?:span|strong|b|em)>)(\s+)\2\b", re.I)
RE_DUP_POLO = re.compile(r"\(Polo\s+DX\)\s*\(Polo\s+positivo\s+a\s+Destra\s*\(DX\)\)", re.I)
RE_SPACE_COMMA = re.compile(r"(?<=\S)\s+,")
RE_PRIMA_DUP = re.compile(r"\bprima\s+di\s+collegare\s+prima\s+il\s+polo\s+positivo\b", re.I)
RE_SNOW_WARN = re.compile(r"Sui cerchi da 17 e 18 pollici[^<]*EN 16662-1\.", re.I)
RE_JR_NOTE = re.compile(
    r"Su Jeep Renegade 1\.6 MultiJet e 1\.0 T3 la batteria di riferimento è il modello L3 70Ah 720A EFB o AGM[^<]*prima dell(?:&#x27;|'|&apos;)ordine\.",
    re.I,
)

JR_MODEL_NOTE = (
    "Su Jeep Renegade 1.6 MultiJet e 1.0 T3 con Start&amp;Stop il formato tipico è L3 "
    "(278 &times; 175 &times; 190 mm, polo positivo a destra). Prima di ordinare controlla sull&apos;etichetta "
    "della batteria montata se è EFB o AGM: in genere non conviene scendere da AGM a EFB, mentre verificare "
    "anche il fissaggio alla base evita resi. Su spazzole tergicristallo controlla l&apos;attacco Pinch Tab "
    "(550 mm lato guida, 500 mm passeggero); sulle lampadine anteriori guarda sempre il libretto o il portalampada "
    "prima dell&apos;ordine, perché tra versioni e restyling convivono alogene H4/H7 e gruppi LED o Xenon. "
    "Se l&apos;avviamento è lento solo dopo lunghe soste, misura prima la tensione a vuoto (con auto ferma da "
    "alcune ore) e l&apos;alternatore a motore acceso: una batteria scarica non è sempre da buttare."
)

JR_GUIDE_SAFETY = (
    "Indossa guanti e occhiali protettivi e lavora con una chiave isolata o evitando di toccare carrozzeria "
    "e morsetto positivo nello stesso momento. Su Renegade con sensore batteria IBS, lo Start&amp;Stop può "
    "impiegare alcuni tragitti prima di riattivarsi dopo la sostituzione. La batteria esausta va conferita "
    "al centro di raccolta o al rivenditore abilitato, mai nei rifiuti domestici."
)

JR_GUIDE_NOTE = (
    "Attrezzi tipici: chiave da 10 mm per i morsetti e chiave da 13 mm con prolunga per la staffa di base. "
    "Se i morsetti mostrano ossido bianco, spazzolali a secco prima di richiudere senza forzare eccessivamente "
    "il dado conico. Dopo il riavvio possono comparire per qualche minuto avvisi temporanei di ESP, sterzo "
    "o pressione pneumatici: in genere spariscono dopo una rotazione del volante a fine corsa e un breve tratto."
)

TEXT_REPLACERS = (
    (RE_DUP_BRAND_PLAIN, r"\1"),
    (RE_DUP_POLO, "(Polo DX)"),
    (RE_PRIMA_DUP, "prima di collegare il polo positivo"),
    (re.compile(r"Kit Manutenzione Completa Consigliato"), "Ricambi di manutenzione ordinaria"),
    (re.compile(r"Risparmio 35[–-]45%"), "Confronto indicativo"),
    (re.compile(r"PreventivoGiusto AI:\s*in 5 secondi confronta"), "PreventivoGiusto confronta"),
    (re.compile(r"Analizza il tuo preventivo gratis"), "Carica il preventivo (anteprima gratuita)"),
    (RE_SPACE_COMMA, ","),
)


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


RENEGADE_SEO_OVERRIDES = {
    "modello/jeep-renegade/index.html": (
        "Batteria Jeep Renegade 1.6 Diesel e 1.0 T3: L3 70Ah OEM",
        "Ricambi Jeep Renegade 1.6 MultiJet (diesel) e 1.0 T3: batteria L3 70Ah 720A EFB/AGM (OEM Mopar 51962495), misure 278x175x190 mm, polo DX e spazzole.",
    ),
    "guida/sostituzione-jeep-renegade/index.html": (
        "Come Sostituire Batteria Jeep Renegade 1.6 Diesel e 1.0 T3",
        "Procedura per cambiare la batteria su Jeep Renegade 1.6 MultiJet (diesel) e 1.0 T3: attrezzi, ordine morsetti, sensore IBS e reset spie.",
    ),
}
RE_TITLE_TAG = re.compile(r"<title\b[^>]*>(.*?)</title>", re.I | re.S)
RE_META_TAG = re.compile(r"<meta\b[^>]*>", re.I)
RE_CONTENT_ATTR = re.compile(r'(\bcontent\s*=\s*)(?:"[^"]*"|\'[^\']*\')', re.I)


def _set_meta_content(tag: str, new_val: str) -> tuple[str, int]:
    m = RE_CONTENT_ATTR.search(tag)
    if not m:
        return tag, 0
    rep = f'{m.group(1)}"{new_val}"'
    new_tag = tag[: m.start()] + rep + tag[m.end() :]
    return new_tag, (1 if new_tag != tag else 0)


def apply_renegade_intent_tweaks(html_text: str, rel_path: str) -> tuple[str, int]:
    spec = RENEGADE_SEO_OVERRIDES.get(rel_path)
    if not spec:
        return html_text, 0
    new_title, new_desc = spec
    out = html_text
    edits = 0

    mt = RE_TITLE_TAG.search(out)
    if mt and mt.group(1).strip() != new_title:
        out = out[: mt.start()] + f"<title>{new_title}</title>" + out[mt.end() :]
        edits += 1

    def _repl_meta(m: re.Match[str]) -> str:
        nonlocal edits
        tag = m.group(0)
        low = tag.lower()
        # Nota: <meta name="description"> e gestito esclusivamente da apply_growth_upgrades.py
        if re.search(r'\bproperty\s*=\s*["\']og:description["\']', low) or re.search(r'\bname\s*=\s*["\']twitter:description["\']', low):
            nt, ch = _set_meta_content(tag, new_desc)
            edits += ch
            return nt
        if re.search(r'\bproperty\s*=\s*["\']og:title["\']', low) or re.search(r'\bname\s*=\s*["\']twitter:title["\']', low):
            nt, ch = _set_meta_content(tag, new_title)
            edits += ch
            return nt
        return tag

    out = RE_META_TAG.sub(_repl_meta, out)

    if rel_path == "modello/jeep-renegade/index.html":
        pairs = [
            ("Su Jeep Renegade 1.6 MultiJet e 1.0 T3 con Start&amp;Stop", "Su Jeep Renegade 1.6 MultiJet (diesel) e 1.0 T3 con Start&amp;Stop"),
            ("il formato tipico è L3 (278 &times; 175 &times; 190 mm", "il formato tipico è L3 (riferimento OEM Mopar 51962495 / 68271676AA, 278 &times; 175 &times; 190 mm"),
        ]
        for a, b in pairs:
            if a in out:
                out = out.replace(a, b, 1)
                edits += 1
    elif rel_path == "guida/sostituzione-jeep-renegade/index.html":
        prefix = "Per i soli codici batteria (OEM Mopar 51962495 / 68271676AA) su 1.6 MultiJet (diesel) e 1.0 T3 consulta la scheda modello Jeep Renegade. "
        old_start = "Attrezzi tipici: chiave da 10 mm"
        if old_start in out and "OEM Mopar 51962495" not in out:
            out = out.replace(old_start, prefix + old_start, 1)
            edits += 1
    return out, edits

def transform_html(html_text: str, rel_path: str) -> Tuple[str, int]:
    changes = 0
    # 1) Rimuove brand duplicato a cavallo di tag inline (es. <span>Jeep</span> Jeep Compass)
    ss_re = re.compile(r"(<script\b[^>]*>.*?</script>|<style\b[^>]*>.*?</style>)", re.I | re.S)
    ss_parts = ss_re.split(html_text)
    n_tag = 0
    for idx_s in range(0, len(ss_parts), 2):
        ss_parts[idx_s], k_t = RE_DUP_BRAND_TAG.subn(r"\1", ss_parts[idx_s])
        n_tag += k_t
    out = "".join(ss_parts)
    changes += n_tag

    # 2) Trasforma solo i nodi di testo (mai <script>, <style>, attributi o URL)
    parts = RE_NON_TEXT.split(out)
    for i in range(0, len(parts), 2):
        seg = parts[i]
        if not seg:
            continue
        new_seg = seg
        for rx, repl in TEXT_REPLACERS:
            new_seg, n = rx.subn(repl, new_seg)
            changes += n
        if rel_path == "guida/sostituzione-jeep-renegade/index.html":
            new_seg, n1 = RE_SNOW_WARN.subn(JR_GUIDE_SAFETY, new_seg)
            new_seg, n2 = RE_JR_NOTE.subn(JR_GUIDE_NOTE, new_seg)
            changes += n1 + n2
        elif rel_path == "modello/jeep-renegade/index.html":
            new_seg, n1 = RE_JR_NOTE.subn(JR_MODEL_NOTE, new_seg)
            changes += n1
        parts[i] = new_seg
    full, n_ren = apply_renegade_intent_tweaks("".join(parts), rel_path)
    return full, changes + n_ren


def run(pub_dir: Path, check_only: bool = False) -> Tuple[int, str]:
    files_mod = 0
    total_changes = 0
    jr_hits = 0
    for fp in sorted(pub_dir.rglob("*.html")):
        if fp.name.startswith("google"):
            continue
        rel = fp.relative_to(pub_dir).as_posix()
        src = fp.read_text(encoding="utf-8", errors="ignore")
        dst, n = transform_html(src, rel)
        if n > 0 and dst != src:
            files_mod += 1
            total_changes += n
            if "jeep-renegade" in rel:
                jr_hits += n
            if not check_only:
                atomic_write(fp, dst)
    msg = f"EDITORIAL(check={check_only}): files_mod={files_mod} edits={total_changes} jr_edits={jr_hits}"
    return (1 if (check_only and files_mod > 0) else 0), msg


class _SelfTests(unittest.TestCase):
    def test_global_cleanup_and_script_safety(self) -> None:
        doc = (
            '<script type="application/ld+json">{"name":"Jeep Jeep test , x"}</script>'
            '<p><span>Jeep</span> Jeep Compass II , Peugeot 2008 (Polo DX) (Polo positivo a Destra (DX))</p>'
            '<p>Risparmio 35–45% · Kit Manutenzione Completa Consigliato · PreventivoGiusto AI: in 5 secondi confronta</p>'
        )
        out1, n1 = transform_html(doc, "modello/altri/index.html")
        self.assertGreater(n1, 0)
        self.assertIn('{"name":"Jeep Jeep test , x"}', out1)
        self.assertIn("<span>Jeep</span> Compass II, Peugeot 2008 (Polo DX)", out1)
        self.assertNotIn("Polo positivo a Destra", out1)
        self.assertIn("Confronto indicativo", out1)
        self.assertIn("Ricambi di manutenzione ordinaria", out1)
        self.assertIn("PreventivoGiusto confronta", out1)
        out2, n2 = transform_html(out1, "modello/altri/index.html")
        self.assertEqual((n2, out1), (0, out2))

    def test_jeep_guide_safety_swap(self) -> None:
        doc = (
            "<p>prima di collegare prima il polo positivo</p>"
            "<p>Sui cerchi da 17 e 18 pollici lo spazio è ridotto: calze omologate EN 16662-1.</p>"
            "<p>Su Jeep Renegade 1.6 MultiJet e 1.0 T3 la batteria di riferimento è il modello L3 70Ah 720A EFB o AGM (codice OEM 51962495) prima dell&#x27;ordine.</p>"
        )
        out1, n1 = transform_html(doc, "guida/sostituzione-jeep-renegade/index.html")
        self.assertGreaterEqual(n1, 3)
        self.assertNotIn("cerchi da 17", out1)
        self.assertIn("sensore batteria IBS", out1)
        self.assertIn("Attrezzi tipici: chiave da 10 mm", out1)
        self.assertIn("OEM Mopar 51962495", out1)
        out2, n2 = transform_html(out1, "guida/sostituzione-jeep-renegade/index.html")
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
