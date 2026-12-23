"""Audit zero-errori di public/: link interni, title/description, viewport, sitemap. Uso: python audit_site.py [cartella]"""
import os, re, sys, glob, html
import xml.etree.ElementTree as ET
from urllib.parse import urlparse, unquote
from collections import defaultdict

_args = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = os.path.abspath(_args[0] if _args else "public")
errors = []

def err(kind, path, msg=""):
    errors.append((kind, os.path.relpath(path, ROOT), msg))

def resolve(path_url):
    p = unquote(path_url.split("#")[0].split("?")[0])
    full = os.path.normpath(os.path.join(ROOT, p.lstrip("/")))
    cands = [full]
    if p.endswith("/") or os.path.isdir(full):
        cands.append(os.path.join(full, "index.html"))
    else:
        cands += [full + ".html", os.path.join(full, "index.html")]
    return any(os.path.isfile(c) for c in cands)

files = [f for f in glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True)]
titles, descs = defaultdict(list), defaultdict(list)
host = None
for f in files:
    s = open(f, encoding="utf-8", errors="replace").read()
    base = os.path.relpath(f, ROOT)
    if base.startswith("google") or base == "404.html":
        continue
    if "preventivogiusto.vercel.app" not in s: err("preventivogiusto-link-mancante", f)
    m = re.search(r"<title>(.*?)</title>", s, re.S)
    t = html.unescape(m.group(1)).strip() if m else ""
    if not t: err("title-vuoto", f)
    else: titles[t].append(f)
    m = re.search(r'<meta[^>]+name=["\']description["\'][^>]*content=["\']([^"\']*)', s, re.I) or \
        re.search(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]*name=["\']description', s, re.I)
    d = html.unescape(m.group(1)).strip() if m else ""
    if not d: err("description-vuota", f)
    else: descs[d].append(f)
    if not re.search(r'<meta[^>]+name=["\']viewport["\']', s, re.I): err("viewport-mancante", f)
    if not re.search(r"<h1[\s>]", s): err("h1-mancante", f)
    if "Affiliato Amazon, ricevo un guadagno" not in s: err("disclaimer-affiliati-mancante", f)
    mc = re.search(r'<link[^>]+rel=["\']canonical["\'][^>]*href=["\']([^"\']+)', s, re.I)
    if not mc: err("canonical-mancante", f)
    elif base != "404.html":
        exp = "/" + base.replace("index.html", "").replace(os.sep, "/")
        if urlparse(mc.group(1)).path != exp: err("canonical-incoerente", f, f"{mc.group(1)} != {exp}")
    for h in re.findall(r'<(?:a|link)\b[^>]*?href=["\']([^"\']+)["\']', re.sub(r'<script\b.*?</script>', '', s, flags=re.S)):
        if h.startswith(("mailto:", "tel:", "javascript:", "#", "data:")): continue
        u = urlparse(h)
        if u.scheme in ("http", "https"):
            if host is None and u.netloc.endswith(".it") and "canonical" in s: pass
            if u.netloc != (host or u.netloc): continue
            if not (u.netloc.endswith("ricambiautocheck.it") or u.netloc.endswith("ricambirobotcheck.it")): continue
            if not resolve(u.path or "/"): err("link-rotto", f, h)
        elif u.scheme == "":
            if h.startswith("//"): continue
            target = h if h.startswith("/") else "/" + os.path.relpath(os.path.join(os.path.dirname(f), h), ROOT)
            if not resolve(target): err("link-rotto", f, h)
# robots.txt e 404.html obbligatori
_rp = os.path.join(ROOT, "robots.txt")
if not os.path.isfile(_rp): err("robots-mancante", _rp)
else:
    _r = open(_rp, encoding="utf-8").read()
    if "Allow: /" not in _r or "Sitemap:" not in _r: err("robots-incompleto", _rp)
if not os.path.isfile(os.path.join(ROOT, "404.html")): err("404-mancante", os.path.join(ROOT, "404.html"))
for t, fl in titles.items():
    if len(fl) > 1: err("title-duplicato", fl[0], f"{len(fl)} pagine: {t[:70]}")
for d, fl in descs.items():
    if len(fl) > 1: err("description-duplicata", fl[0], f"{len(fl)} pagine: {d[:70]}")
for x in glob.glob(os.path.join(ROOT, "**", "*.xml"), recursive=True):
    try: ET.parse(x)
    except Exception as e: err("xml-invalido", x, str(e))
# URL in sitemap -> file esistente
for x in glob.glob(os.path.join(ROOT, "sitemap*.xml")):
    try:
        for loc in ET.parse(x).getroot().iter():
            if loc.tag.endswith("}loc") and loc.text:
                u = urlparse(loc.text.strip())
                if not resolve(u.path or "/"): err("sitemap-url-inesistente", x, loc.text)
    except Exception: pass
# --fix-legacy: rende univoci title/description delle pagine storiche flat (*.html) senza toccare le pagine generate (*/index.html)
if "--fix-legacy" in sys.argv:
    for rx, groups in ((r"(<title>)(.*?)(</title>)", titles), (r'(<meta[^>]+name=["\']description["\'][^>]*content=["\'])([^"\']*)(["\'])', descs)):
        for val, fl in groups.items():
            if len(fl) < 2: continue
            for f in fl:
                if f.endswith("index.html"): continue
                tag = os.path.splitext(os.path.basename(f))[0]
                src = open(f, encoding="utf-8").read()
                new = re.sub(rx, lambda m: m.group(1) + m.group(2) + " [Rif. " + tag + "]" + m.group(3), src, count=1, flags=re.S)
                open(f, "w", encoding="utf-8").write(new)
    print("Fix legacy applicato: rieseguire l'audit")
    sys.exit(0)
kinds = defaultdict(int)
for k, p, m in errors: kinds[k] += 1
for k, p, m in errors[:60]: print(f"[{k}] {p} {m}")
print(f"\nPagine HTML: {len(files)} | Errori: {len(errors)} | {dict(kinds)}")
sys.exit(1 if errors else 0)
