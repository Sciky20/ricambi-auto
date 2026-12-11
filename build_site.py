import html
import json
import os
import re
import struct
import time
import urllib.parse
import zlib
from datetime import datetime
import requests

# ==========================================
# CONFIGURAZIONE PORTALE (ricambiautocheck.it v1.0)
# ==========================================
NOME_PORTALE = "RicambiAuto Check"
DOMINIO_SITO = "https" + "://ricambiautocheck.it"
INDEXNOW_ENDPOINT = "https" + "://api.indexnow.org/indexnow"
AMAZON_TAG = "ricambirobot-21"
EBAY_CAMPID = "5339253914"
INDEXNOW_KEY = os.environ.get("INDEXNOW_KEY", "8f4e2a9c1b7d40369e5a1c8b2d7f4e90")
CONTACT_EMAIL = "redazione@ricambiautocheck.it"
MAX_AI_CALLS_PER_RUN = 15
MAX_AI_SECONDS = 75
OUTPUT_DIR = "public"
DB_FILE = "database.json"

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

BESTSELLER_KEYWORDS = [
    "panda", "fiat 500", "golf", "sandero", "yaris", "renegade", "ypsilon",
    "clio", "fiesta", "honda sh", "c3", "208", "captur", "t-roc", "tiguan",
    "qashqai", "tucson", "sportage", "500x", "giulietta", "alfa", "bmw serie 1",
    "audi a3", "mercedes classe a", "vespa", "tmax", "yamaha mt", "bmw gs"
]

CORE_CSS = r"""
*, *::before, *::after { box-sizing: border-box; }
html { line-height: 1.55; -webkit-text-size-adjust: 100%; scroll-behavior: smooth; }
body { margin: 0; font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #f6f5f0; color: #141413; -webkit-font-smoothing: antialiased; }
a { color: inherit; text-decoration: none; }
svg { display: inline-block; vertical-align: middle; flex-shrink: 0; }
table { border-collapse: collapse; width: 100%; }
button, input, select { font-family: inherit; }
button { cursor: pointer; border: none; }
h1, h2, h3, p, ul { margin: 0; }
ul { padding: 0; list-style: none; }
input:focus, select:focus { outline: none; border-color: #0f2942; box-shadow: 0 0 0 3px rgba(15, 41, 66, 0.14); }

.font-editorial { font-family: 'Fraunces', Georgia, serif; letter-spacing: -0.02em; }
.font-mono { font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace; }
.wrap-4 { max-width: 56rem; margin: 0 auto; padding: 0 1rem; }
.wrap-5 { max-width: 66rem; margin: 0 auto; padding: 0 1rem; }

.topbar { position: sticky; top: 0; z-index: 50; background: #fff; border-bottom: 2px solid #0f2942; }
.topbar-in { max-width: 66rem; margin: 0 auto; padding: 0 1rem; height: 4.25rem; display: flex; justify-content: space-between; align-items: center; gap: 0.75rem; }
.brand-logo { display: flex; align-items: center; gap: 0.625rem; }
.brand-mark { width: 2.25rem; height: 2.25rem; border-radius: 0.375rem; background: #0f2942; color: #fff; display: flex; align-items: center; justify-content: center; }
.nav-links { display: flex; align-items: center; gap: 0.4rem; }
.nav-link { display: none; font-size: 0.75rem; font-weight: 700; color: #57534e; padding: 0.375rem 0.5rem; }
.nav-link:hover { color: #0f2942; }
.nav-rev { display: none; font-size: 11px; font-family: 'JetBrains Mono', monospace; background: #f6f5f0; border: 1px solid #e2dfd7; padding: 0.25rem 0.625rem; border-radius: 0.25rem; color: #57534e; }
.btn-nav { font-size: 0.75rem; font-weight: 700; background: #0f2942; color: #fff; padding: 0.5rem 0.75rem; border-radius: 0.25rem; }

.hero-band { background: #efece4; border-bottom: 1px solid #e2dfd7; padding: 2.25rem 0; }
.hero-white { background: #fff; border-bottom: 1px solid #e2dfd7; padding: 2.25rem 0; }
.card { background: #fff; border: 1px solid #e2dfd7; border-radius: 0.75rem; box-shadow: 0 1px 2px rgba(20, 20, 19, 0.04); }
.card-top { border-top: 4px solid #0f2942; overflow: hidden; }
.card-err { border-top: 4px solid #c83218; overflow: hidden; }
.card-head { padding: 1.5rem; background: #faf9f5; border-bottom: 1px solid #e2dfd7; }
.card-body { padding: 1.5rem; }
.box-soft { background: #faf9f5; border: 1px solid #e2dfd7; border-radius: 0.5rem; padding: 1rem; }
.box-ok { background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 0.5rem; padding: 1rem; }
.box-warn { background: #fef2f0; border: 2px solid #c83218; border-radius: 0.5rem; padding: 1rem; }
.box-amber { background: #fffbeb; border: 1px solid #fde68a; border-radius: 0.5rem; padding: 1rem; }
.box-cad { background: #0b1f3a; border: 1px solid #0f2942; border-radius: 0.5rem; padding: 1rem; color: #fff; margin-bottom: 1.5rem; }

.badge { display: inline-flex; align-items: center; gap: 0.35rem; font-size: 11px; font-weight: 700; padding: 0.25rem 0.6rem; border-radius: 0.25rem; border: 1px solid #e2dfd7; background: #fff; color: #0f2942; }
.badge-ok { background: #f0fdf4; border-color: #bbf7d0; color: #14532d; font-family: 'JetBrains Mono', monospace; }
.badge-red { background: #c83218; border-color: #c83218; color: #fff; font-family: 'JetBrains Mono', monospace; text-transform: uppercase; }
.badge-red-soft { background: #fef2f0; border-color: #f8c4ba; color: #c83218; }
.badge-petrol { background: #0f2942; border-color: #0f2942; color: #fff; font-family: 'JetBrains Mono', monospace; text-transform: uppercase; }

.jump-bar { display: flex; gap: 0.4rem; overflow-x: auto; white-space: nowrap; padding: 0.65rem 1.5rem; background: #fff; border-bottom: 1px solid #e2dfd7; }
.jump-pill { font-size: 11px; font-weight: 700; color: #57534e; background: #f6f5f0; border: 1px solid #e2dfd7; padding: 0.3rem 0.65rem; border-radius: 0.25rem; }
.jump-pill:hover { border-color: #0f2942; color: #0f2942; }

.grid-2 { display: grid; grid-template-columns: 1fr; gap: 0.75rem; }
.grid-3 { display: grid; grid-template-columns: 1fr; gap: 0.875rem; }
.grid-4 { display: grid; grid-template-columns: 1fr; gap: 0.875rem; }

.btn-amz { display: flex; align-items: center; justify-content: center; gap: 0.5rem; background: #f59e0b; color: #141413; font-weight: 800; font-size: 0.875rem; padding: 0.85rem 1.1rem; border-radius: 0.375rem; transition: background 0.15s; }
.btn-amz:hover { background: #d97706; }
.btn-eby { display: flex; align-items: center; justify-content: center; gap: 0.5rem; background: #1d4ed8; color: #fff; font-weight: 800; font-size: 0.875rem; padding: 0.85rem 1.1rem; border-radius: 0.375rem; transition: background 0.15s; }
.btn-eby:hover { background: #1e40af; }
.btn-petrol { display: flex; align-items: center; justify-content: center; gap: 0.5rem; background: #0f2942; color: #fff; font-weight: 800; font-size: 0.875rem; padding: 0.85rem 1.1rem; border-radius: 0.375rem; transition: background 0.15s; }
.btn-petrol:hover { background: #091b2c; }
.btn-ink { display: flex; align-items: center; justify-content: center; gap: 0.5rem; background: #141413; color: #fff; font-weight: 800; font-size: 0.875rem; padding: 0.85rem 1.1rem; border-radius: 0.375rem; transition: background 0.15s; }
.btn-ink:hover { background: #0f2942; }
.btn-sm { font-size: 11px; font-weight: 700; background: #fff; color: #141413; border: 1px solid #cfc9bc; padding: 0.3rem 0.6rem; border-radius: 0.25rem; }
.btn-sm:hover { background: #efece4; }

.tbl-wrap { border: 1px solid #e2dfd7; border-radius: 0.5rem; overflow: hidden; background: #fff; margin-bottom: 1.5rem; }
.tbl-head { background: #faf9f5; padding: 0.75rem 1rem; border-bottom: 1px solid #e2dfd7; display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; }
.tbl th { background: #faf9f5; padding: 0.65rem 0.9rem; font-size: 0.75rem; font-weight: 700; color: #57534e; text-align: left; border-bottom: 1px solid #e2dfd7; }
.tbl td { padding: 0.7rem 0.9rem; font-size: 0.8125rem; border-top: 1px solid #e2dfd7; vertical-align: middle; }

.m-card { display: flex; flex-direction: column; justify-content: space-between; background: #fff; padding: 1.15rem; border-radius: 0.5rem; border: 1px solid #e2dfd7; transition: all 0.15s; }
.m-card:hover { border-color: #0f2942; box-shadow: 0 6px 16px rgba(15, 41, 66, 0.08); }
.sticky-mob { position: fixed; bottom: 0; left: 0; right: 0; z-index: 40; background: #fff; border-top: 2px solid #0f2942; padding: 0.55rem 0.75rem; box-shadow: 0 -4px 12px rgba(0, 0, 0, 0.08); }

.footer { background: #fff; color: #57534e; border-top: 2px solid #0f2942; margin-top: 3.5rem; padding: 2.5rem 0 4.5rem; }
.hidden { display: none !important; }
.bg-verify-active { background: #15803d !important; color: #fff !important; border-color: #15803d !important; }
.box-checked { background: #dcfce7 !important; border-color: #15803d !important; }

@media (min-width: 640px) {
  .wrap-4, .wrap-5 { padding: 0 1.5rem; }
  .nav-link { display: inline-block; }
  .card-head, .card-body { padding: 1.75rem; }
  .grid-2 { grid-template-columns: repeat(2, 1fr); }
  .grid-3 { grid-template-columns: repeat(3, 1fr); }
  .grid-4 { grid-template-columns: repeat(2, 1fr); }
  .sticky-mob { display: none; }
  .footer { padding-bottom: 2.5rem; }
}
@media (min-width: 900px) {
  .nav-rev { display: inline-flex; }
  .grid-4 { grid-template-columns: repeat(4, 1fr); }
}
"""

COMMON_JS = """
<script>
function copyCodeText(code, btnId) {
    var btn = document.getElementById(btnId);
    function done() {
        if (!btn) return;
        var orig = btn.getAttribute('data-orig') || btn.innerHTML;
        btn.setAttribute('data-orig', orig);
        btn.innerHTML = 'Copiato OK';
        btn.classList.add('bg-verify-active');
        setTimeout(function() { btn.innerHTML = orig; btn.classList.remove('bg-verify-active'); }, 1800);
    }
    if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(code).then(done).catch(function() { fallbackCopy(code, done); });
    } else { fallbackCopy(code, done); }
}
function fallbackCopy(text, cb) {
    var ta = document.createElement('textarea');
    ta.value = text; ta.style.position = 'fixed'; ta.style.left = '-9999px';
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); cb(); } catch (e) {}
    document.body.removeChild(ta);
}
function togglePreCheck(el) {
    if (!el) return;
    var badge = el.querySelector('.chk-state');
    var on = el.getAttribute('data-checked') === '1';
    el.setAttribute('data-checked', on ? '0' : '1');
    el.classList.toggle('box-checked', !on);
    if (badge) badge.textContent = on ? 'Tocca per confermare' : 'Verificato OK';
}
</script>
"""


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")


def clean_search_term(text):
    return str(text).split("/")[0].split("(")[0].strip()


def format_vehicle_name(item):
    brand = item["marca"].split("/")[0].strip()
    mod = re.sub(r"\([^)]*\)", "", item["modello"]).strip()
    mod = mod.replace("/", " ")
    mod = re.sub(r"\s{2,}", " ", mod).strip()
    return f"{brand} {mod}".strip()


def sanitize_prose(text):
    if not text:
        return ""
    s = str(text)
    s = re.sub(r"\(\(([^()]+)\)\)", r"(\1)", s)
    s = s.replace(" / ", ", ")
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def is_moto_or_scooter(item):
    cat_l = item.get("categoria", "").lower()
    return ("moto" in cat_l) or ("scooter" in cat_l) or ("non applicabile" in item.get("spazzole_tergicristallo", "").lower())


def extract_din_short(din_str):
    raw = re.sub(r"\([^)]*\)", "", str(din_str)).strip()
    return raw.split("/")[0].strip() if raw else str(din_str).strip()


def extract_din_group_slug(din_str):
    m = re.match(r"^(L1B|L1|L2|L3|L4|L5|B20R|B24R|YTZ\w+|YTX\w+)", str(din_str).strip(), re.IGNORECASE)
    if m:
        code = m.group(1).upper()
        ah_m = re.search(r"(\d{1,3})\s*Ah", str(din_str), re.IGNORECASE)
        label = f"{code} {ah_m.group(1)}Ah" if ah_m else code
        return slugify(label), label
    clean_d = extract_din_short(din_str)
    return slugify(clean_d[:18]), clean_d[:24]


def extract_tire_sizes(tires_str):
    matches = re.findall(r"\b\d{3}/\d{2}[\s-]?R?\d{2}\b", str(tires_str), re.IGNORECASE)
    res, seen = [], set()
    for m in matches:
        norm = re.sub(r"\s+", " ", m.upper()).strip()
        sl = slugify(norm)
        if sl and sl not in seen:
            seen.add(sl)
            res.append({"label": norm, "slug": sl})
    return res


def parse_price_range(price_str):
    nums = re.findall(r"\d+(?:[.,]\d+)?", str(price_str))
    if len(nums) >= 2:
        low, high = float(nums[0].replace(",", ".")), float(nums[1].replace(",", "."))
        return f"{min(low, high):.2f}", f"{max(low, high):.2f}"
    if len(nums) == 1:
        val = float(nums[0].replace(",", "."))
        return f"{val:.2f}", f"{val:.2f}"
    return "45.00", "140.00"


def extract_ah_value(din_str):
    m = re.search(r"(\d{1,3})\s*Ah", str(din_str), re.IGNORECASE)
    return int(m.group(1)) if m else 60


def extract_cca_value(din_str):
    m = re.search(r"(\d{3,4})\s*A\b", str(din_str))
    return int(m.group(1)) if m else 540


def get_cat_group(categoria):
    c = categoria.lower()
    if "moto" in c or "scooter" in c:
        return "moto-e-scooter"
    if "suv" in c or "crossover" in c:
        return "suv-e-crossover"
    if "berline" in c or "compatte" in c or "station" in c:
        return "berline-e-compatte"
    if "ibride" in c or "elettriche" in c:
        return "auto-ibride"
    return "utilitarie-e-citycar"


CATEGORIES_META = {
    "utilitarie-e-citycar": {"name": "Batterie, Tergicristalli e Catene per Auto Utilitarie e Citycar", "short": "Utilitarie & Citycar", "desc": "Archivio tecnico verificato per Fiat Panda, Fiat 500, Dacia Sandero, Lancia Ypsilon, Renault Clio e Ford Fiesta: batterie EFB/AGM, spazzole e misure pneumatici."},
    "berline-e-compatte": {"name": "Ricambi e Accessori Auto Berline, Compatte e Station Wagon", "short": "Berline & Compatte", "desc": "Codici batteria DIN L3/L4 AGM, spazzole tergicristallo Aerotwin, lampadine fari e catene da neve per Volkswagen Golf, Audi A3, BMW Serie 1 e Mercedes."},
    "suv-e-crossover": {"name": "Batterie, Catene da Neve e Spazzole per SUV e Crossover", "short": "SUV & Crossover", "desc": "Specifiche tecniche per Jeep Renegade, Fiat 500X, Nissan Qashqai, Hyundai Tucson e Kia Sportage con verifica spessore catene 7 mm."},
    "auto-ibride": {"name": "Batterie Servizi 12V e Ricambi per Auto Ibride", "short": "Auto Ibride", "desc": "Batterie ausiliarie 12V con sfiato gas, spazzole tergicristallo e accessori omologati per Toyota Yaris Hybrid, Corolla, C-HR e Renault E-Tech."},
    "moto-e-scooter": {"name": "Batterie AGM, Candele e Manutenzione Moto e Scooter", "short": "Moto & Scooter", "desc": "Batterie sigillate AGM/Gel ad alto spunto (YTZ8V, YTX9-BS, YTX12-BS), dimensioni vano e mantenitori di carica per Honda SH, Yamaha TMAX e BMW GS."}
}

PROBLEM_HUBS = {
    "batteria-scarica-start-stop": {"title": "Batteria Auto Scarica o Errore Start&Stop Non Disponibile: Tabella EFB e AGM", "short": "Batteria & Start&Stop", "desc": "Come scegliere tra batteria EFB e AGM per auto con Start&Stop, verifica polarità destra o sinistra e reset sistema BMS."},
    "spazzole-tergicristallo-misure-attacchi": {"title": "Misure Spazzole Tergicristallo e Tipi di Attacco per Modello Auto", "short": "Spazzole Tergicristallo", "desc": "Tabella completa delle lunghezze in millimetri (lato guida e passeggero) e innesti Pinch Tab, Top Lock, Baionetta e U-Hook."},
    "catene-da-neve-auto-non-catenabili": {"title": "Catene da Neve 7 mm e Calze Omologate EN 16662-1 per Misura Pneumatico", "short": "Catene & Calze Neve", "desc": "Guida alla scelta tra catene a ingombro ridotto da 7 mm e calze da neve omologate per cerchi in lega non catenabili."},
    "batteria-moto-scooter-inverno": {"title": "Batteria Moto e Scooter Scarica: Sigle AGM (YTZ / YTX) e Misure Vano", "short": "Batterie Moto & Scooter", "desc": "Tabella comparativa delle batterie moto AGM sigillate ad alto spunto per scooter con Start&Stop e moto stradali."}
}


def get_problem_hub_for_item(item):
    if is_moto_or_scooter(item):
        return "batteria-moto-scooter-inverno"
    if "7 mm" in item.get("avviso_compatibilita", "").lower() or "catenabil" in item.get("avviso_compatibilita", "").lower():
        return "catene-da-neve-auto-non-catenabili"
    return "batteria-scarica-start-stop"


def get_vehicle_blueprint_svg(item):
    din_esc = html.escape(extract_din_short(item["codice_batteria_din"]))
    dim_esc = html.escape(item["dimensioni_batteria_mm"])
    oem_esc = html.escape(clean_search_term(item["codice_oem"]))
    moto = is_moto_or_scooter(item)
    polo_lbl = "POLO SX (+)" if "sx" in item["dimensioni_batteria_mm"].lower() else "POLO DX (+)"

    if moto:
        body = f'<rect x="125" y="42" width="170" height="76" rx="6" fill="#0f2942" stroke="#38bdf8" stroke-width="1.8"/><rect x="142" y="34" width="24" height="8" rx="1" fill="#1e3a5f" stroke="#94a3b8" stroke-width="1.5"/><rect x="254" y="34" width="24" height="8" rx="1" fill="#7f1d1d" stroke="#f87171" stroke-width="1.5"/><text x="210" y="75" text-anchor="middle" fill="#f8fafc" font-family="monospace" font-size="11" font-weight="bold">{din_esc}</text><text x="210" y="93" text-anchor="middle" fill="#7dd3fc" font-family="monospace" font-size="9">OEM: {oem_esc}</text><text x="210" y="143" text-anchor="middle" fill="#e2e8f0" font-family="monospace" font-size="10">Vano Batteria: {dim_esc}</text>'
        sub = "TAVOLA 01 — SCHEMA BATTERIA AGM MOTO / SCOOTER (12V DC)"
    else:
        tergi_esc = html.escape(item["spazzole_tergicristallo"].split("(")[0].strip())
        gomme_esc = html.escape(item["misure_pneumatici"].split(",")[0].strip())
        body = f'<rect x="65" y="42" width="150" height="74" rx="5" fill="#0f2942" stroke="#38bdf8" stroke-width="1.8"/><rect x="82" y="34" width="22" height="8" fill="#1e3a5f" stroke="#94a3b8" stroke-width="1.4"/><rect x="176" y="34" width="22" height="8" fill="#7f1d1d" stroke="#f87171" stroke-width="1.4"/><text x="140" y="74" text-anchor="middle" fill="#f8fafc" font-family="monospace" font-size="10.5" font-weight="bold">{din_esc}</text><text x="140" y="91" text-anchor="middle" fill="#7dd3fc" font-family="monospace" font-size="8.5">{polo_lbl}</text><rect x="235" y="42" width="155" height="33" rx="4" fill="#0f2942" stroke="#fbbf24" stroke-width="1.5"/><text x="312" y="62" text-anchor="middle" fill="#fde68a" font-family="monospace" font-size="8.5">Tergi: {tergi_esc}</text><rect x="235" y="83" width="155" height="33" rx="4" fill="#0f2942" stroke="#34d399" stroke-width="1.5"/><text x="312" y="103" text-anchor="middle" fill="#6ee7b7" font-family="monospace" font-size="8.5">Gomma: {gomme_esc}</text><text x="210" y="143" text-anchor="middle" fill="#e2e8f0" font-family="monospace" font-size="10">Quota Alloggiamento DIN: {dim_esc}</text>'
        sub = "TAVOLA 01 — BLUEPRINT BATTERIA DIN, TERGICRISTALLI E PNEUMATICI"

    return f'<div class="box-cad"><div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:0.5rem;margin-bottom:0.6rem"><span class="font-mono" style="font-size:11px;font-weight:700;color:#7dd3fc">{sub}</span><span class="font-mono" style="font-size:11px;color:#cbd5e1">OEM: {oem_esc}</span></div><svg viewBox="0 0 420 156" style="width:100%;max-height:175px" role="img" aria-label="Schema tecnico veicolo"><defs><pattern id="cadGrid" width="20" height="20" patternUnits="userSpaceOnUse"><path d="M 20 0 L 0 0 0 20" fill="none" stroke="#16355c" stroke-width="0.8"/></pattern></defs><rect width="420" height="156" rx="4" fill="#0b1f3a"/><rect width="420" height="156" rx="4" fill="url(#cadGrid)"/>{body}</svg></div>'


def discover_gemini_models():
    preferred = ["models/gemini-flash-latest", "models/gemini-2.5-flash", "models/gemini-2.0-flash"]
    if not GEMINI_API_KEY:
        return []
    url = "https" + "://generativelanguage.googleapis.com/v1beta/models"
    try:
        res = requests.get(url, headers={"x-goog-api-key": GEMINI_API_KEY}, timeout=10)
        res.raise_for_status()
        available = {m.get("name", "") for m in res.json().get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])}
        chosen = [m for m in preferred if m in available]
        return chosen if chosen else preferred
    except Exception:
        return preferred


def call_gemini_ai(item, candidate_models):
    if not GEMINI_API_KEY or not candidate_models:
        return None, "disabled"
    v_name = format_vehicle_name(item)
    din_s = extract_din_short(item["codice_batteria_din"])
    oem_s = clean_search_term(item["codice_oem"])

    prompt = f"""
    Sei un ricambista e meccanico italiano esperto. Scrivi in italiano naturale, chiaro e autorevole per il veicolo: {v_name}.
    Dati tecnici: batteria {din_s}, codice OEM {oem_s}, misure {item['dimensioni_batteria_mm']}, tergicristalli {item['spazzole_tergicristallo']}, pneumatici {item['misure_pneumatici']}, lampadine {item['lampadine_fari']}.
    REGOLE TASSATIVE:
    - NON usare MAI barre oblique (/) né doppie parentesi nei testi.
    - Usa sempre gli articoli italiani corretti.
    Restituisci SOLO JSON valido:
    {{
      "nota_tecnica": "Paragrafo pratico di 60 parole sulla scelta e sostituzione della batteria e dei ricambi principali su {v_name}.",
      "sintomo_guasto": "Frase naturale di 18-22 parole sui segnali di batteria scarica o ricambi usurati su {v_name}.",
      "faq": [
        {{"q": "Che batteria monta {v_name}?", "a": "Risposta chiara di 30 parole con sigla DIN, Ah e tecnologia EFB o AGM."}},
        {{"q": "Quali spazzole tergicristallo o ricambi sono compatibili con {v_name}?", "a": "Risposta chiara di 30 parole."}},
        {{"q": "Bisogna resettare la centralina dopo il cambio batteria su {v_name}?", "a": "Risposta pratica di 30 parole."}}
      ],
      "guida_passi": [
        {{"name": "Verifica sigla DIN e polarità", "text": "Istruzione pratica di 30 parole citando {din_s} e {item['dimensioni_batteria_mm']}."}},
        {{"name": "Scollegamento in sicurezza dei morsetti", "text": "Istruzione pratica di 30 parole sull'ordine corretto polo negativo prima del positivo su {v_name}."}},
        {{"name": "Fissaggio nuovo accumulatore", "text": "Istruzione pratica di 30 parole sul bloccaggio della staffa inferiore e ricollegamento morsetti."}},
        {{"name": "Controllo avviamento e reset spie", "text": "Istruzione pratica di 30 parole su avviamento, sterzo e verifica Start&Stop."}}
      ]
    }}
    """
    payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json"}}
    saw_rate_limit = False
    for model_name in list(candidate_models):
        url = "https" + f"://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent"
        try:
            res = requests.post(url, headers={"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"}, json=payload, timeout=12)
            if res.status_code == 404:
                candidate_models.remove(model_name)
                continue
            if res.status_code == 429:
                saw_rate_limit = True
                continue
            if res.status_code >= 500:
                continue
            res.raise_for_status()
            raw_text = res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            if raw_text.startswith("```"):
                raw_text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text, flags=re.DOTALL).strip()
            parsed = json.loads(raw_text)
            time.sleep(4.2)
            return parsed, "ok"
        except Exception:
            continue
    return (None, "rate_limit") if saw_rate_limit else (None, "server_error")


def get_editorial_content(item):
    v_name = format_vehicle_name(item)
    din_s = extract_din_short(item["codice_batteria_din"])
    oem_s = clean_search_term(item["codice_oem"])
    moto = is_moto_or_scooter(item)

    if moto:
        sintomo = f"Avviamento lento a freddo, spegnimento del quadro all'accensione o blocco del sistema Start&Stop su {v_name}."
        nota = f"Per {v_name} è indispensabile montare una batteria sigillata AGM con sigla {din_s} (codice OEM {oem_s}) e ingombro massimo di {item['dimensioni_batteria_mm']}. Le batterie sigillate non richiedono rabbocco d'acido, resistono alle vibrazioni e garantiscono lo spunto necessario anche dopo soste invernali."
        steps = [
            {"name": "Controllo sigla AGM e polarità morsetti", "text": f"Verifica nel vano batteria di {v_name} la corrispondenza con la sigla {din_s}, le misure {item['dimensioni_batteria_mm']} e la posizione del polo positivo."},
            {"name": "Scollegamento del cavo negativo e poi positivo", "text": f"Spegni il quadro di {v_name}, rimuovi il coperchio del vano batteria e svita prima il morsetto nero negativo e successivamente il rosso positivo."},
            {"name": "Inserimento nuova batteria AGM", "text": "Posiziona la nuova batteria nell'alloggiamento, collega prima il cavo positivo rosso, poi il negativo nero e applica un velo di grasso protettivo sui poli."},
            {"name": "Verifica tensione e avviamento", "text": "Gira la chiave su ON, controlla che la strumentazione si accenda senza cali di luminosità e avvia il motore per verificare la ricarica del regolatore."}
        ]
    else:
        sintomo = f"Avviamento difficoltoso al mattino, messaggio Start&Stop non disponibile sul cruscotto o reset dell'orologio su {v_name}."
        nota = f"Su {v_name} la batteria di riferimento è il modello {din_s} (codice OEM {oem_s}) con dimensioni {item['dimensioni_batteria_mm']}. Rispetta sempre la tecnologia richiesta dal costruttore (EFB o AGM per versioni con Start&Stop) e controlla lunghezza e attacco delle spazzole ({item['spazzole_tergicristallo']}) prima dell'ordine."
        steps = [
            {"name": "Verifica codice DIN, misure e tecnologia", "text": f"Controlla sull'etichetta della batteria installata su {v_name} la sigla {din_s}, le dimensioni {item['dimensioni_batteria_mm']} e la posizione del polo positivo."},
            {"name": "Scollegamento morsetti a quadro spento", "text": f"Spegni il motore, estrai la chiave e attendi 5 minuti per lo spegnimento delle centraline di {v_name}; scollega prima il morsetto negativo nero e poi il positivo rosso."},
            {"name": "Montaggio nuova batteria e staffa di blocco", "text": "Allenta il fermo inferiore alla base del vano, estrai la batteria esaurita verticalmente, inserisci la nuova e fissa saldamente la staffa prima di collegare prima il polo positivo e poi il negativo."},
            {"name": "Avviamento e calibrazione spie cruscotto", "text": f"Avvia {v_name}; se compare la spia servosterzo o ESP, ruota il volante a fine corsa a destra e a sinistra per completare l'apprendimento."}
        ]

    faq = [
        {"q": f"Quale batteria monta {v_name}?", "a": f"Il riferimento tecnico è {din_s} (codice OEM {oem_s}) con ingombro {item['dimensioni_batteria_mm']}."},
        {"q": f"Posso montare una batteria con più Ampere (Ah o CCA) su {v_name}?", "a": "Sì, purché le dimensioni esterne in millimetri, il bordo inferiore di fissaggio e la posizione del polo positivo siano identici."},
        {"q": f"Quali misure di spazzole e pneumatici usa {v_name}?", "a": f"Spazzole: {item['spazzole_tergicristallo']}. Pneumatici omologati a libretto: {item['misure_pneumatici']}."}
    ]
    return {
        "nota_tecnica": sanitize_prose(nota),
        "sintomo_guasto": sanitize_prose(sintomo),
        "faq": [{"q": sanitize_prose(x["q"]), "a": sanitize_prose(x["a"])} for x in faq],
        "guida_passi": [{"name": sanitize_prose(s["name"]), "text": sanitize_prose(s["text"])} for s in steps]
    }


def get_diagnostic_rows(item):
    din_s = extract_din_short(item["codice_batteria_din"])
    if is_moto_or_scooter(item):
        return [
            ("Relè avviamento che ticchetta / Motorino fermo", "Crollo di tensione sotto carico per solfatazione celle", f"Sostituire batteria AGM ({din_s})"),
            ("Start&Stop (Idling Stop) disattivato", "Tensione a riposo inferiore a 12,4V", f"Nuova batteria ad alto spunto {din_s}"),
            ("Batteria scarica dopo 10 giorni di fermo", "Assorbimento antifurto o autoscarica invernale", "Collegare mantenitore di carica 12V AGM")
        ]
    return [
        ("Avviso Start&Stop non disponibile / Batteria debole", "Capacità residua inferiore al 65% o batteria standard montata al posto di EFB/AGM", f"Installare batteria EFB/AGM ({din_s})"),
        ("Avviamento lento a freddo / Spegnimento display", "Corrente di spunto (CCA) insufficiente", f"Sostituire pacco batteria {din_s}"),
        ("Spazzole che saltellano o lasciano strisce d'acqua", "Gomma cristallizzata o profilo aerodinamico usurato", f"Montare spazzole {item['spazzole_tergicristallo'].split('(')[0].strip()}")
    ]


def build_affiliate_links(item, suffix=""):
    v_name = format_vehicle_name(item)
    din_s = extract_din_short(item["codice_batteria_din"])
    moto = is_moto_or_scooter(item)

    raw_batt = f"batteria {v_name} {din_s}"
    if moto:
        raw_sec = f"mantenitore carica batteria moto 12v agm"
        sec_title = "Mantenitore di Carica Intelligente 12V AGM/Litio"
        raw_ter = f"olio motore filtro {v_name}"
        ter_title = f"Kit Tagliando Olio e Filtro {v_name}"
        raw_acc = f"avviatore emergenza moto auto litio"
        acc_title = "Avviatore Portatile di Emergenza al Litio"
    else:
        raw_sec = f"spazzole tergicristallo bosch aerotwin {v_name}"
        sec_title = f"Spazzole Tergicristallo ({item['spazzole_tergicristallo'].split('(')[0].strip()})"
        first_tire = item["misure_pneumatici"].split(",")[0].strip()
        raw_ter = f"catene neve 7mm calze omologate {first_tire}"
        ter_title = f"Catene 7 mm e Calze Omologate ({first_tire})"
        lamp_clean = clean_search_term(item["lampadine_fari"])
        raw_acc = f"lampadine auto {lamp_clean} omologate" if "led" not in lamp_clean.lower() else f"avviatore emergenza auto batteria litio"
        acc_title = f"Lampadine Fari Omologate ({lamp_clean})" if "led" not in lamp_clean.lower() else "Avviatore Portatile di Emergenza 12V"

    tag_s = f"-{suffix}" if suffix else ""
    amz_base = "https" + "://www.amazon.it/s"
    eby_base = "https" + "://www.ebay.it/sch/i.html"

    return (
        f"{amz_base}?k={urllib.parse.quote_plus(raw_batt)}&tag={AMAZON_TAG}",
        f"{eby_base}?_nkw={urllib.parse.quote_plus(raw_batt)}&mkcid=1&mkrid=724-53478-19255-0&siteid=101&campid={EBAY_CAMPID}&customid={item['id']}-bat{tag_s}&toolid=10001&mkevt=1",
        f"{amz_base}?k={urllib.parse.quote_plus(raw_sec)}&tag={AMAZON_TAG}",
        f"{eby_base}?_nkw={urllib.parse.quote_plus(raw_sec)}&mkcid=1&mkrid=724-53478-19255-0&siteid=101&campid={EBAY_CAMPID}&customid={item['id']}-sec{tag_s}&toolid=10001&mkevt=1",
        sec_title,
        f"{amz_base}?k={urllib.parse.quote_plus(raw_ter)}&tag={AMAZON_TAG}",
        ter_title,
        f"{amz_base}?k={urllib.parse.quote_plus(raw_acc)}&tag={AMAZON_TAG}",
        acc_title
    )


def get_head_assets(title, desc, canonical_url, extra_head=""):
    fonts_api = "https" + "://fonts.googleapis.com"
    fonts_cdn = "https" + "://fonts.gstatic.com"
    return f"""<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>{title}</title><meta name="description" content="{desc}"><link rel="canonical" href="{canonical_url}"><meta property="og:type" content="website"><meta property="og:locale" content="it_IT"><meta property="og:site_name" content="{NOME_PORTALE}"><meta property="og:title" content="{title}"><meta property="og:description" content="{desc}"><meta property="og:url" content="{canonical_url}"><link rel="preconnect" href="{fonts_api}"><link rel="preconnect" href="{fonts_cdn}" crossorigin><link href="{fonts_api}/css2?family=Fraunces:opsz,wght@9..144,700;9..144,800&family=JetBrains+Mono:wght@500;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet"><style>{CORE_CSS}</style>{extra_head}"""


def get_navbar(today_str):
    return f"""<header class="topbar"><div class="topbar-in"><a href="/" class="brand-logo"><div class="brand-mark"><svg width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><rect x="3" y="6" width="18" height="13" rx="2"/><path stroke-linecap="round" stroke-linejoin="round" d="M7 6V4h3v2M14 6V4h3v2M8 12h2M14 12h2M15 11v2"/></svg></div><div><div style="display:flex;align-items:center;gap:0.35rem"><span class="font-editorial" style="font-weight:800;font-size:1.1rem;line-height:1">RicambiAuto</span><span class="badge-red" style="font-size:10px;padding:1px 5px;border-radius:3px">OEM</span></div><span style="font-size:10px;font-weight:600;text-transform:uppercase;letter-spacing:0.06em;color:#78716c;display:block;margin-top:2px">Archivio Tecnico Auto &amp; Moto</span></div></a><div class="nav-links"><span class="nav-rev">Rev. {today_str}</span><a href="/categoria/utilitarie-e-citycar/" class="nav-link">Citycar</a><a href="/categoria/berline-e-compatte/" class="nav-link">Berline</a><a href="/categoria/suv-e-crossover/" class="nav-link">SUV</a><a href="/categoria/auto-ibride/" class="nav-link">Ibride</a><a href="/categoria/moto-e-scooter/" class="nav-link">Moto</a><a href="/" class="btn-nav">Indice</a></div></div></header>"""


def get_footer(brands_list, din_list, tires_list):
    brand_links = " &middot; ".join([f'<a href="/marca/{b["slug"]}/">{html.escape(b["name"])}</a>' for b in brands_list[:18]])
    din_links = " &middot; ".join([f'<a href="/batteria/{d["slug"]}/" class="font-mono">{html.escape(d["label"])}</a>' for d in din_list[:15]])
    tire_links = " &middot; ".join([f'<a href="/gomme/{t["slug"]}/" class="font-mono">{html.escape(t["label"])}</a>' for t in tires_list[:15]])
    cat_links = " &middot; ".join([f'<a href="/categoria/{s}/">{m["short"]}</a>' for s, m in CATEGORIES_META.items()])
    prob_links = " &middot; ".join([f'<a href="/problema/{s}/">{m["short"]}</a>' for s, m in PROBLEM_HUBS.items()])
    return f"""<footer class="footer"><div class="wrap-5"><div style="border-bottom:1px solid #e2dfd7;padding-bottom:1.25rem;margin-bottom:1.25rem;font-size:0.75rem;line-height:1.7"><p style="margin-bottom:0.5rem"><strong style="color:#141413">Categorie Veicoli:</strong> {cat_links} &middot; <a href="/mappa-completa/" style="color:#0f2942;font-weight:700">Indice Completo Sito</a></p><p style="margin-bottom:0.5rem"><strong style="color:#141413">Guide Rapide:</strong> {prob_links}</p><p style="margin-bottom:0.5rem"><strong style="color:#141413">Costruttori:</strong> {brand_links}</p><p style="margin-bottom:0.5rem"><strong style="color:#141413">Batterie DIN / AGM:</strong> {din_links}</p><p><strong style="color:#141413">Misure Pneumatici:</strong> {tire_links}</p></div><div class="grid-3" style="font-size:0.75rem;line-height:1.6;padding-bottom:1.25rem;border-bottom:1px solid #e2dfd7"><div><strong style="color:#141413;display:block;margin-bottom:0.3rem">{NOME_PORTALE} Italia</strong>Archivio tecnico indipendente. I marchi automobilistici e motociclistici citati appartengono ai rispettivi proprietari e sono usati al solo scopo descrittivo di compatibilità (Art. 21 CPI).</div><div><strong style="color:#141413;display:block;margin-bottom:0.3rem">Protocollo di Verifica</strong>Dati incrociati con tabelle DIN, libretti d'uso e cataloghi ufficiali. <a href="/metodo-di-verifica/" style="color:#0f2942;font-weight:700">Leggi il metodo &rarr;</a></div><div><strong style="color:#141413;display:block;margin-bottom:0.3rem">Informativa Affiliazione</strong>In qualità di Affiliato Amazon io ricevo un guadagno dagli acquisti idonei. Il sito partecipa inoltre a eBay Partner Network senza sovrapprezzo per l'utente.</div></div><div style="padding-top:1rem;display:flex;flex-wrap:wrap;justify-content:space-between;gap:0.75rem;font-size:0.75rem;color:#78716c"><span>&copy; {datetime.now().year} {NOME_PORTALE} (ricambiautocheck.it)</span><div style="display:flex;gap:1rem"><a href="/metodo-di-verifica/">Metodo</a><a href="/privacy-e-note-legali/">Privacy &amp; Note Legali</a><a href="/mappa-completa/">Mappa HTML</a><a href="/" style="color:#0f2942;font-weight:700">Torna all'indice &uarr;</a></div></div></div></footer>"""


def get_affiliate_block(item, amz_bat, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title, page_url, suffix="main"):
    din_s = extract_din_short(item["codice_batteria_din"])
    oem_s = clean_search_term(item["codice_oem"])
    code_js = oem_s.replace("'", "\\'")
    btn_id = f"copyBtn_{suffix}"
    wa_url = f"[https://api.whatsapp.com/send?text=](https://api.whatsapp.com/send?text=){urllib.parse.quote(f'Scheda {format_vehicle_name(item)} - Batteria {din_s} (OEM {oem_s}): {page_url}')}"

    return f"""<div class="box-warn" style="margin-bottom:1.25rem">
        <div style="display:flex;align-items:center;gap:0.45rem;margin-bottom:0.35rem">
            <span class="badge-red" style="font-size:10px;padding:2px 6px;border-radius:3px">ATTENZIONE COMPATIBILITÀ</span>
            <strong style="font-size:0.8rem;color:#991b1b">Verifica tecnica obbligatoria prima dell'acquisto</strong>
        </div>
        <p style="font-size:0.825rem;color:#7f1d1d;line-height:1.55">{html.escape(item['avviso_compatibilita'])}</p>
    </div>

    <div id="prezzi" class="box-ok" style="margin-bottom:1.25rem">
        <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.5rem;margin-bottom:0.75rem">
            <strong style="font-size:0.75rem;text-transform:uppercase;letter-spacing:0.05em;color:#14532d">Checklist Pre-Ordine (Tocca i 3 riquadri per confermare)</strong>
            <div style="display:flex;gap:0.4rem">
                <button type="button" id="{btn_id}" onclick="copyCodeText('{code_js}', '{btn_id}')" class="btn-sm">Copia Codice OEM</button>
                <a href="{wa_url}" target="_blank" rel="noopener" class="btn-sm" style="color:#14532d">WhatsApp</a>
            </div>
        </div>
        <div class="grid-3" style="font-size:0.75rem">
            <div onclick="togglePreCheck(this)" data-checked="0" style="cursor:pointer;background:#fff;padding:0.7rem;border-radius:0.375rem;border:1px solid #bbf7d0">
                <div style="display:flex;justify-content:space-between;font-size:10px"><span style="color:#78716c;font-weight:700">01. SIGLA DIN / TECNOLOGIA</span><span class="chk-state font-mono" style="color:#15803d;font-weight:700">Tocca per confermare</span></div>
                <strong class="font-mono" style="color:#14532d;display:block;margin-top:0.25rem">{html.escape(item['codice_batteria_din'])}</strong>
            </div>
            <div onclick="togglePreCheck(this)" data-checked="0" style="cursor:pointer;background:#fff;padding:0.7rem;border-radius:0.375rem;border:1px solid #bbf7d0">
                <div style="display:flex;justify-content:space-between;font-size:10px"><span style="color:#78716c;font-weight:700">02. MISURE &amp; POLO POSITIVO</span><span class="chk-state font-mono" style="color:#15803d;font-weight:700">Tocca per confermare</span></div>
                <strong class="font-mono" style="display:block;margin-top:0.25rem">{html.escape(item['dimensioni_batteria_mm'])}</strong>
            </div>
            <div onclick="togglePreCheck(this)" data-checked="0" style="cursor:pointer;background:#fff;padding:0.7rem;border-radius:0.375rem;border:1px solid #bbf7d0">
                <div style="display:flex;justify-content:space-between;font-size:10px"><span style="color:#78716c;font-weight:700">03. CODICE OEM RIFERIMENTO</span><span class="chk-state font-mono" style="color:#15803d;font-weight:700">Tocca per confermare</span></div>
                <strong class="font-mono" style="display:block;margin-top:0.25rem">{html.escape(item['codice_oem'])}</strong>
            </div>
        </div>
    </div>

    <div style="display:flex;flex-direction:column;gap:0.9rem;margin-bottom:1.5rem">
        <div style="padding:1.15rem;border-radius:0.5rem;border:2px solid #0f2942;background:#fff">
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:0.5rem;margin-bottom:0.75rem">
                <div><span class="badge badge-red-soft" style="font-size:10px">01. Batteria Avviamento Verificata</span><h2 style="font-size:1rem;font-weight:800;margin-top:0.35rem">Batteria {html.escape(din_s)} ({html.escape(item['fascia_prezzo_batteria'])})</h2></div>
                <span style="font-size:0.75rem;color:#78716c">Consegna rapida e reso 30 gg</span>
            </div>
            <div class="grid-2">
                <a href="{amz_bat}" target="_blank" rel="nofollow sponsored noopener" class="btn-amz">Verifica Prezzo su Amazon.it &rarr;</a>
                <a href="{eby_bat}" target="_blank" rel="nofollow sponsored noopener" class="btn-eby">Confronta su eBay.it &rarr;</a>
            </div>
        </div>

        <div style="padding:1.15rem;border-radius:0.5rem;border:1px solid #e2dfd7;background:#fff">
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:0.5rem;margin-bottom:0.75rem">
                <div><span class="badge" style="font-size:10px">02. Manutenzione Periodica</span><h2 style="font-size:1rem;font-weight:800;margin-top:0.35rem">{html.escape(sec_title)} ({html.escape(item['fascia_prezzo_tergi'])})</h2></div>
                <span style="font-size:0.75rem;color:#78716c">Attacco specifico verificato</span>
            </div>
            <div class="grid-2">
                <a href="{amz_sec}" target="_blank" rel="nofollow sponsored noopener" class="btn-petrol">Vedi su Amazon.it &rarr;</a>
                <a href="{eby_sec}" target="_blank" rel="nofollow sponsored noopener" class="btn-ink">Confronta su eBay.it &rarr;</a>
            </div>
        </div>

        <div class="grid-2">
            <div class="box-soft" style="display:flex;flex-direction:column;justify-content:space-between;gap:0.65rem">
                <div><span style="font-size:10px;font-weight:700;text-transform:uppercase;color:#78716c">03. Dotazione Stagionale</span><p style="font-size:0.85rem;font-weight:800;margin-top:0.15rem">{html.escape(ter_title)}</p></div>
                <a href="{amz_ter}" target="_blank" rel="nofollow sponsored noopener" class="btn-sm" style="text-align:center;padding:0.55rem">Controlla su Amazon.it &rarr;</a>
            </div>
            <div class="box-soft" style="display:flex;flex-direction:column;justify-content:space-between;gap:0.65rem">
                <div><span style="font-size:10px;font-weight:700;text-transform:uppercase;color:#78716c">04. Sicurezza &amp; Emergenza</span><p style="font-size:0.85rem;font-weight:800;margin-top:0.15rem">{html.escape(acc_title)}</p></div>
                <a href="{amz_acc}" target="_blank" rel="nofollow sponsored noopener" class="btn-sm" style="text-align:center;padding:0.55rem">Controlla su Amazon.it &rarr;</a>
            </div>
        </div>
    </div>"""


def get_related_grid(item, db):
    related = [x for x in db if x["marca"].lower() == item["marca"].lower() and x["id"] != item["id"]]
    if len(related) < 4:
        related.extend([x for x in db if x["categoria"] == item["categoria"] and x["id"] != item["id"] and x not in related][:4 - len(related)])
    return "".join([
        f'<a href="/modello/{r["id"]}/" class="m-card"><div><span class="badge" style="font-size:10px">{html.escape(r["marca"])}</span><p style="font-weight:700;font-size:0.875rem;margin-top:0.5rem">{html.escape(format_vehicle_name(r))}</p></div><p class="font-mono" style="font-size:0.75rem;color:#78716c;margin-top:0.5rem">{html.escape(extract_din_short(r["codice_batteria_din"]))}</p></a>'
        for r in related[:4]
    ])


def generate_model_page(item, db, brands_list, din_list, tires_list, din_map, today_str):
    amz_bat, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title = build_affiliate_links(item)
    brand_slug = slugify(item["marca"])
    cat_slug = get_cat_group(item["categoria"])
    prob_slug = get_problem_hub_for_item(item)
    prob_meta = PROBLEM_HUBS[prob_slug]
    canonical_url = f"{DOMINIO_SITO}/modello/{item['id']}/"

    v_name = format_vehicle_name(item)
    din_s = extract_din_short(item["codice_batteria_din"])
    oem_s = clean_search_term(item["codice_oem"])
    oem_js = oem_s.replace("'", "\\'")
    low_p, high_p = parse_price_range(item["fascia_prezzo_batteria"])

    title = f"Batteria, Tergicristalli e Catene {v_name} ({din_s}) - Compatibilità e Prezzi {today_str}"
    desc = f"Scheda tecnica {v_name}: batteria {item['codice_batteria_din']} ({item['dimensioni_batteria_mm']}), spazzole tergicristallo, misure gomme {item['misure_pneumatici']} e prezzi."

    din_slug, din_label = extract_din_group_slug(item["codice_batteria_din"])
    siblings = [s for s in din_map.get(din_slug, {}).get("items", []) if s["id"] != item["id"]]
    sibling_html = ""
    if siblings:
        sib_links = ", ".join([f'<a href="/modello/{s["id"]}/" style="font-weight:700;color:#0f2942;text-decoration:underline">{html.escape(format_vehicle_name(s))}</a>' for s in siblings[:6]])
        sibling_html = f'<div class="box-soft" style="border-left:4px solid #0f2942;margin-bottom:1.25rem;font-size:0.75rem;color:#57534e"><strong style="color:#141413">Compatibilità Incrociata Verificata:</strong> lo stesso formato batteria <a href="/batteria/{din_slug}/" class="font-mono" style="font-weight:700;color:#0f2942;text-decoration:underline">{html.escape(din_label)}</a> è utilizzato anche su {sib_links}.</div>'

    tire_objs = extract_tire_sizes(item["misure_pneumatici"])
    tire_links_html = " &middot; ".join([f'<a href="/gomme/{t["slug"]}/" class="font-mono" style="color:#0f2942;font-weight:700;text-decoration:underline">{html.escape(t["label"])}</a>' for t in tire_objs]) if tire_objs else html.escape(item["misure_pneumatici"])

    ah_base = extract_ah_value(item["codice_batteria_din"])
    cca_base = extract_cca_value(item["codice_batteria_din"])
    calc_html = f"""<div id="calcolatore" class="box-soft" style="margin-bottom:1.5rem">
        <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:0.5rem;margin-bottom:0.4rem"><strong style="font-size:0.75rem;text-transform:uppercase">Calcolatore Upgrade Capacità (Ah) &amp; Spunto (CCA)</strong><span class="badge-ok" style="padding:2px 8px;border-radius:4px;font-size:11px">Standard Veicolo: {ah_base}Ah / {cca_base}A</span></div>
        <p style="font-size:0.75rem;color:#57534e;margin-bottom:0.6rem">Inserisci i valori di <strong>Ah</strong> e <strong>Spunto (A)</strong> della batteria che stai valutando per verificare se è sicura su {html.escape(v_name)}:</p>
        <div style="display:flex;flex-wrap:wrap;gap:0.5rem">
            <input type="number" id="inAh" placeholder="Ah nuova (es. {ah_base + 5})" style="flex:1;min-width:140px;padding:0.55rem 0.75rem;border-radius:0.375rem;border:1px solid #e2dfd7;background:#fff;font-size:0.85rem">
            <input type="number" id="inCca" placeholder="Spunto A (es. {cca_base + 40})" style="flex:1;min-width:140px;padding:0.55rem 0.75rem;border-radius:0.375rem;border:1px solid #e2dfd7;background:#fff;font-size:0.85rem">
            <button type="button" onclick="checkAutoBatt({ah_base}, {cca_base})" class="btn-petrol" style="padding:0.55rem 1rem;font-size:0.75rem">Verifica Compatibilità</button>
        </div>
        <p id="battCalcOut" class="hidden box-ok" style="font-size:0.75rem;font-weight:700;margin-top:0.65rem"></p>
    </div>
    <script>function checkAutoBatt(minAh,minCca){{var a=parseFloat(document.getElementById('inAh').value),c=parseFloat(document.getElementById('inCca').value),o=document.getElementById('battCalcOut');if(!a||!c){{o.textContent='Inserisci entrambi i valori numerici (Ah e Spunto in Ampere).';o.style.background='#fef2f0';o.style.color='#991b1b';o.classList.remove('hidden');return;}}if(a<minAh||c<minCca){{o.textContent='ATTENZIONE: capacità o spunto inferiore allo standard ('+minAh+'Ah / '+minCca+'A). Rischio difficoltà avviamento a freddo.';o.style.background='#fef2f0';o.style.color='#991b1b';}}else{{var extra=Math.round(((c-minCca)/minCca)*100);o.textContent='COMPATIBILE AL 100%: spunto pari o superiore (+'+extra+'% rispetto al minimo '+minCca+'A). Verifica solo misure vano e tecnologia EFB/AGM.';o.style.background='#f0fdf4';o.style.color='#14532d';}}o.classList.remove('hidden');}}</script>"""

    faq_schema, faq_html = [], ""
    for f in item["faq_ai"]:
        faq_schema.append({"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}})
        faq_html += f'<div class="box-soft" style="margin-bottom:0.75rem"><h3 style="font-size:0.95rem;font-weight:700;color:#141413"><span class="font-mono" style="color:#c83218;margin-right:0.4rem">D.</span>{html.escape(f["q"])}</h3><p style="font-size:0.85rem;color:#57534e;margin-top:0.4rem;line-height:1.6">{html.escape(f["a"])}</p></div>'

    schema_ctx = "https" + "://schema.org"
    schemas_graph = json.dumps({
        "@context": schema_ctx,
        "@graph": [
            {"@type": "Product", "name": f"Batteria e Ricambi {v_name}", "description": desc, "brand": {"@type": "Brand", "name": item["marca"]}, "mpn": oem_s, "category": item["categoria"], "offers": {"@type": "AggregateOffer", "priceCurrency": "EUR", "lowPrice": low_p, "highPrice": high_p, "offerCount": "6", "availability": f"{schema_ctx}/InStock"}},
            {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Catalogo", "item": f"{DOMINIO_SITO}/"}, {"@type": "ListItem", "position": 2, "name": item["marca"], "item": f"{DOMINIO_SITO}/marca/{brand_slug}/"}, {"@type": "ListItem", "position": 3, "name": v_name, "item": canonical_url}]},
            {"@type": "FAQPage", "mainEntity": faq_schema}
        ]
    }, ensure_ascii=False)

    head_html = get_head_assets(html.escape(title), html.escape(desc), canonical_url, f'<script type="application/ld+json">{schemas_graph}</script>')

    return f"""<!DOCTYPE html><html lang="it"><head>{head_html}</head><body>{get_navbar(today_str)}
    <main class="wrap-4" style="padding-top:1.75rem;padding-bottom:2rem">
        <nav style="font-size:0.75rem;color:#78716c;margin-bottom:1rem;overflow-x:auto;white-space:nowrap"><a href="/">Catalogo</a> / <a href="/categoria/{cat_slug}/">{CATEGORIES_META[cat_slug]['short']}</a> / <a href="/marca/{brand_slug}/">{html.escape(item['marca'])}</a> / <strong style="color:#141413">{html.escape(v_name)}</strong></nav>

        <div class="card card-top" style="margin-bottom:1.75rem">
            <div class="card-head">
                <div style="display:flex;flex-wrap:wrap;gap:0.4rem;margin-bottom:0.75rem">
                    <span class="badge badge-ok">SPECIFICHE VERIFICATE</span>
                    <a href="/categoria/{cat_slug}/" class="badge">{html.escape(item['categoria'])}</a>
                    <a href="/problema/{prob_slug}/" class="badge badge-red-soft">{html.escape(prob_meta['short'])}</a>
                </div>
                <h1 class="font-editorial" style="font-size:1.7rem;font-weight:800;line-height:1.2">Batteria, Tergicristalli e Catene {html.escape(v_name)}</h1>
                <p style="color:#57534e;font-size:0.875rem;margin-top:0.5rem">Dati tecnici verificati per formato batteria DIN, dimensioni vano in millimetri, attacco spazzole tergicristallo e misure pneumatici.</p>

                <div style="margin-top:1rem;padding:0.85rem;border-radius:0.5rem;background:#fff;border:2px solid #0f2942;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.75rem">
                    <div style="display:flex;flex-wrap:wrap;align-items:center;gap:0.5rem;font-size:0.75rem">
                        <a href="/batteria/{din_slug}/" class="font-mono" style="font-weight:700;color:#0f2942;background:#f6f5f0;padding:0.3rem 0.55rem;border-radius:0.25rem;border:1px solid #e2dfd7">{html.escape(din_s)}</a>
                        <span class="font-mono" style="font-weight:800">{html.escape(item['fascia_prezzo_batteria'])}</span>
                        <button type="button" id="copyBtn_hero" onclick="copyCodeText('{oem_js}', 'copyBtn_hero')" class="btn-sm">Copia OEM ({html.escape(oem_s)})</button>
                    </div>
                    <div class="grid-2" style="min-width:240px">
                        <a href="{amz_bat}" target="_blank" rel="nofollow sponsored noopener" class="btn-amz" style="padding:0.5rem 0.75rem;font-size:0.75rem">Vedi su Amazon.it &rarr;</a>
                        <a href="{eby_bat}" target="_blank" rel="nofollow sponsored noopener" class="btn-eby" style="padding:0.5rem 0.75rem;font-size:0.75rem">Vedi su eBay.it &rarr;</a>
                    </div>
                </div>
            </div>

            <div class="jump-bar">
                <a href="#specifiche" class="jump-pill">Tabella Veicolo</a>
                <a href="#confronto" class="jump-pill">Officina vs Online</a>
                <a href="#prezzi" class="jump-pill">Prezzi &amp; Store</a>
                <a href="#calcolatore" class="jump-pill">Calcolatore Ah/CCA</a>
                <a href="#errori" class="jump-pill">Diagnosi &amp; Montaggio</a>
            </div>

            <div class="card-body">
                <div class="grid-4" style="margin-bottom:1.25rem">
                    <div class="box-soft"><span style="font-size:10px;font-weight:700;color:#78716c">BATTERIA DIN</span><p class="font-mono" style="font-size:0.8rem;font-weight:700;color:#0f2942;margin-top:0.25rem"><a href="/batteria/{din_slug}/" style="text-decoration:underline">{html.escape(item['codice_batteria_din'])}</a></p></div>
                    <div class="box-soft"><span style="font-size:10px;font-weight:700;color:#78716c">MISURE &amp; POLO</span><p class="font-mono" style="font-size:0.75rem;font-weight:700;margin-top:0.25rem">{html.escape(item['dimensioni_batteria_mm'])}</p></div>
                    <div class="box-soft"><span style="font-size:10px;font-weight:700;color:#78716c">TERGICRISTALLI</span><p style="font-size:0.75rem;font-weight:700;margin-top:0.25rem">{html.escape(item['spazzole_tergicristallo'])}</p></div>
                    <div class="box-soft"><span style="font-size:10px;font-weight:700;color:#78716c">PNEUMATICI</span><p style="font-size:0.75rem;font-weight:700;margin-top:0.25rem">{tire_links_html}</p></div>
                </div>

                {sibling_html}
                {get_vehicle_blueprint_svg(item)}

                <div id="confronto" class="tbl-wrap">
                    <div class="tbl-head"><strong style="font-size:0.75rem;text-transform:uppercase">Confronto Acquisto: Officina / Concessionaria vs Ricambio Online</strong><span class="badge-ok" style="padding:2px 7px;border-radius:4px;font-size:11px">Risparmio 35–45%</span></div>
                    <div style="overflow-x:auto"><table class="tbl"><thead><tr><th>Voce di Spesa</th><th>Officina / Ricambista Fisico</th><th style="color:#15803d">Acquisto Diretto Amazon / eBay</th></tr></thead><tbody>
                        <tr><td style="font-weight:600;color:#57534e">Batteria {html.escape(din_s)}</td><td>€135 – €220 (listino banco)</td><td class="font-mono" style="color:#15803d;font-weight:700">{html.escape(item['fascia_prezzo_batteria'])}</td></tr>
                        <tr><td style="font-weight:600;color:#57534e">Spazzole Tergicristallo</td><td>€38 – €52</td><td class="font-mono" style="color:#15803d;font-weight:700">{html.escape(item['fascia_prezzo_tergi'])}</td></tr>
                        <tr><td style="font-weight:600;color:#57534e">Catene / Calze Omologate</td><td>€75 – €135</td><td class="font-mono" style="color:#15803d;font-weight:700">{html.escape(item['fascia_prezzo_catene'])}</td></tr>
                        <tr><td style="font-weight:600;color:#57534e">Garanzia e Reso</td><td>Scontrino negozio fisico</td><td>Reso gratuito 30 giorni e consegna rapida</td></tr>
                    </tbody></table></div>
                </div>

                {get_affiliate_block(item, amz_bat, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title, canonical_url, suffix="model")}
                {calc_html}

                <div id="errori" class="box-soft" style="border-left:4px solid #c83218;margin-bottom:1.5rem;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.75rem">
                    <div style="flex:1;min-width:220px"><span style="font-size:10px;font-weight:700;text-transform:uppercase;color:#c83218">Diagnosi &amp; Procedura Sostituzione</span><p style="font-size:0.8125rem;font-weight:800;margin-top:0.15rem">{html.escape(item['sintomo_guasto_ai'])}</p></div>
                    <div style="display:flex;gap:0.5rem"><a href="/diagnosi/errori-{item['id']}/" class="btn-sm" style="padding:0.55rem 0.85rem">Tabella Sintomi</a><a href="/guida/sostituzione-{item['id']}/" class="btn-petrol" style="padding:0.55rem 0.9rem;font-size:0.75rem;background:#c83218">Guida Montaggio &rarr;</a></div>
                </div>

                <div id="specifiche" class="tbl-wrap" style="margin-bottom:0">
                    <div class="tbl-head"><strong style="font-size:0.75rem;text-transform:uppercase">Scheda Tecnica Completa {html.escape(v_name)}</strong></div>
                    <table class="tbl"><tbody>
                        <tr><th style="width:34%;background:#faf9f5">Costruttore e Modello</th><td style="font-weight:700">{html.escape(v_name)}</td></tr>
                        <tr><th style="background:#faf9f5">Batteria Standard / Start&amp;Stop</th><td class="font-mono" style="color:#0f2942;font-weight:700">{html.escape(item['codice_batteria_din'])}</td></tr>
                        <tr><th style="background:#faf9f5">Codici OEM Equivalenti</th><td class="font-mono">{html.escape(item['codice_oem'])}</td></tr>
                        <tr><th style="background:#faf9f5">Dimensioni Vano e Polarità</th><td class="font-mono">{html.escape(item['dimensioni_batteria_mm'])}</td></tr>
                        <tr><th style="background:#faf9f5">Spazzole Tergicristallo</th><td>{html.escape(item['spazzole_tergicristallo'])}</td></tr>
                        <tr><th style="background:#faf9f5">Misure Pneumatici (Catene/Calze)</th><td>{tire_links_html}</td></tr>
                        <tr><th style="background:#faf9f5">Lampadine Fari Anteriori</th><td>{html.escape(item['lampadine_fari'])}</td></tr>
                    </tbody></table>
                </div>
            </div>
        </div>

        <div class="card card-body" style="margin-bottom:1.5rem">
            <h2 class="font-editorial" style="font-size:1.15rem;font-weight:800;margin-bottom:0.6rem">Note Tecniche di Montaggio e Sicurezza</h2>
            <p style="color:#57534e;font-size:0.9rem;line-height:1.65">{html.escape(item['nota_tecnica_ai'])}</p>
        </div>

        <div class="card card-body" style="margin-bottom:1.5rem">
            <h2 class="font-editorial" style="font-size:1.15rem;font-weight:800;margin-bottom:0.85rem">Domande Frequenti su {html.escape(v_name)}</h2>
            {faq_html}
        </div>

        <div><h2 style="font-size:0.75rem;font-weight:800;text-transform:uppercase;color:#78716c;margin-bottom:0.75rem">Altri Modelli Verificati ({html.escape(item['marca'])})</h2><div class="grid-4">{get_related_grid(item, db)}</div></div>
    </main>

    {get_footer(brands_list, din_list, tires_list)}
    <div class="sticky-mob"><div class="grid-2" style="gap:0.5rem"><a href="{amz_bat}" target="_blank" rel="nofollow sponsored noopener" class="btn-amz" style="padding:0.6rem;font-size:0.75rem">Batteria Amazon &rarr;</a><a href="{amz_sec}" target="_blank" rel="nofollow sponsored noopener" class="btn-petrol" style="padding:0.6rem;font-size:0.75rem">Ricambi &amp; Tergi &rarr;</a></div></div>
    {COMMON_JS}
</body></html>"""


def generate_guide_page(item, db, brands_list, din_list, tires_list, today_str):
    amz_bat, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title = build_affiliate_links(item, suffix="guida")
    brand_slug = slugify(item["marca"])
    v_name = format_vehicle_name(item)
    din_s = extract_din_short(item["codice_batteria_din"])
    steps = item["guida_passi_ai"]
    canonical_url = f"{DOMINIO_SITO}/guida/sostituzione-{item['id']}/"

    title = f"Sostituzione Batteria e Ricambi {v_name} - Procedura Sicura {today_str}"
    desc = f"Guida passo-passo per sostituire la batteria ({din_s}) e le spazzole tergicristallo su {v_name} senza errori alla centralina."
    schema_ctx = "https" + "://schema.org"
    schemas = json.dumps({"@context": schema_ctx, "@graph": [{"@type": "HowTo", "name": title, "description": desc, "step": [{"@type": "HowToStep", "name": s["name"], "text": s["text"]} for s in steps]}, {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Catalogo", "item": f"{DOMINIO_SITO}/"}, {"@type": "ListItem", "position": 2, "name": v_name, "item": f"{DOMINIO_SITO}/modello/{item['id']}/"}, {"@type": "ListItem", "position": 3, "name": "Guida", "item": canonical_url}]}]}, ensure_ascii=False)
    steps_html = "".join([f'<div class="box-soft" style="display:flex;gap:0.85rem;margin-bottom:0.75rem"><div class="brand-mark font-mono" style="width:2rem;height:2rem;font-size:0.75rem;font-weight:700;flex-shrink:0">0{i}</div><div><h3 style="font-size:0.95rem;font-weight:700">{html.escape(s["name"])}</h3><p style="font-size:0.85rem;color:#57534e;margin-top:0.3rem;line-height:1.6">{html.escape(s["text"])}</p></div></div>' for i, s in enumerate(steps, 1)])

    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(desc), canonical_url, f'<script type="application/ld+json">{schemas}</script>')}</head><body>{get_navbar(today_str)}
    <main class="wrap-4" style="padding-top:1.75rem;padding-bottom:2rem">
        <nav style="font-size:0.75rem;color:#78716c;margin-bottom:1rem"><a href="/">Catalogo</a> / <a href="/marca/{brand_slug}/">{html.escape(item['marca'])}</a> / <a href="/modello/{item['id']}/">{html.escape(v_name)}</a> / <strong style="color:#141413">Guida Montaggio</strong></nav>
        <div class="card card-top" style="margin-bottom:1.75rem">
            <div class="card-head"><span class="badge-petrol" style="padding:3px 8px;border-radius:4px;font-size:11px">PROCEDURA OFFICINA</span><h1 class="font-editorial" style="font-size:1.65rem;font-weight:800;margin-top:0.65rem">Sostituzione Batteria e Manutenzione {html.escape(v_name)}</h1><p style="color:#57534e;font-size:0.875rem;margin-top:0.4rem">{html.escape(item['sintomo_guasto_ai'])} Batteria di riferimento: <strong class="font-mono" style="color:#0f2942">{html.escape(din_s)}</strong>.</p></div>
            <div class="card-body">
                <div class="box-soft" style="margin-bottom:1.25rem;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.75rem"><div><span style="font-size:10px;font-weight:700;color:#78716c">VEICOLO DI RIFERIMENTO</span><p style="font-size:0.875rem;font-weight:800">{html.escape(v_name)} &mdash; {html.escape(item['dimensioni_batteria_mm'])}</p></div><div style="display:flex;gap:0.5rem"><a href="/diagnosi/errori-{item['id']}/" class="btn-sm" style="color:#c83218">Diagnosi Sintomi</a><a href="/modello/{item['id']}/" class="btn-sm">&larr; Scheda Tecnica</a></div></div>
                <h2 class="font-editorial" style="font-size:1.15rem;font-weight:800;margin-bottom:0.85rem">Procedura Passo-Passo</h2>{steps_html}
                <h2 class="font-editorial" style="font-size:1.15rem;font-weight:800;margin:1.25rem 0 0.75rem">Ricambi Compatibili Pronti per il Montaggio</h2>
                {get_affiliate_block(item, amz_bat, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title, canonical_url, suffix="guide")}
                <div class="box-soft"><h3 style="font-size:0.875rem;font-weight:800;margin-bottom:0.35rem">Note del Tecnico</h3><p style="font-size:0.85rem;color:#57534e;line-height:1.6">{html.escape(item['nota_tecnica_ai'])}</p></div>
            </div>
        </div>
        <div class="grid-4">{get_related_grid(item, db)}</div>
    </main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>"""


def generate_diagnosis_page(item, db, brands_list, din_list, tires_list, today_str):
    amz_bat, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title = build_affiliate_links(item, suffix="diagnosi")
    brand_slug = slugify(item["marca"])
    v_name = format_vehicle_name(item)
    din_s = extract_din_short(item["codice_batteria_din"])
    canonical_url = f"{DOMINIO_SITO}/diagnosi/errori-{item['id']}/"
    title = f"Problemi Batteria, Start&Stop e Ricambi {v_name}: Diagnosi ({today_str})"
    desc = f"Tabella diagnosi rapida per problemi di avviamento, Start&Stop non disponibile e ricambi ({din_s}) su {v_name}."
    rows = "".join([f'<tr><td style="font-weight:700;color:#c83218;background:#fef2f0">{html.escape(e)}</td><td style="color:#57534e">{html.escape(c)}</td><td style="font-weight:700;color:#14532d">{html.escape(f)}</td></tr>' for e, c, f in get_diagnostic_rows(item)])
    schema_ctx = "https" + "://schema.org"
    schemas = json.dumps({"@context": schema_ctx, "@graph": [{"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f"Perché {v_name} segnala Start&Stop non disponibile o fatica ad avviarsi?", "acceptedAnswer": {"@type": "Answer", "text": f"{item['sintomo_guasto_ai']} Verifica la batteria {din_s}."}}]}, {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Catalogo", "item": f"{DOMINIO_SITO}/"}, {"@type": "ListItem", "position": 2, "name": v_name, "item": f"{DOMINIO_SITO}/modello/{item['id']}/"}, {"@type": "ListItem", "position": 3, "name": "Diagnosi", "item": canonical_url}]}]}, ensure_ascii=False)

    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(desc), canonical_url, f'<script type="application/ld+json">{schemas}</script>')}</head><body>{get_navbar(today_str)}
    <main class="wrap-4" style="padding-top:1.75rem;padding-bottom:2rem">
        <nav style="font-size:0.75rem;color:#78716c;margin-bottom:1rem"><a href="/">Catalogo</a> / <a href="/marca/{brand_slug}/">{html.escape(item['marca'])}</a> / <a href="/modello/{item['id']}/">{html.escape(v_name)}</a> / <strong style="color:#141413">Diagnosi</strong></nav>
        <div class="card card-err" style="margin-bottom:1.75rem">
            <div class="card-head"><span class="badge-red" style="padding:3px 8px;border-radius:4px;font-size:11px">DIAGNOSI VEICOLO</span><h1 class="font-editorial" style="font-size:1.65rem;font-weight:800;margin-top:0.65rem">Diagnosi Batteria, Start&amp;Stop e Usura {html.escape(v_name)}</h1><p style="color:#57534e;font-size:0.875rem;margin-top:0.4rem">Identifica la causa del problema su {html.escape(v_name)} e verifica il ricambio <strong class="font-mono" style="color:#0f2942">{html.escape(din_s)}</strong>.</p></div>
            <div class="card-body">
                <div class="tbl-wrap"><div class="tbl-head"><strong style="font-size:0.75rem;text-transform:uppercase">Tabella Sintomi e Interventi Risolutivi</strong></div><table class="tbl"><thead><tr><th>Sintomo / Avviso Cruscotto</th><th>Causa Tecnica</th><th>Ricambio Consigliato</th></tr></thead><tbody>{rows}</tbody></table></div>
                {get_affiliate_block(item, amz_bat, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title, canonical_url, suffix="diag")}
                <div class="box-soft" style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:0.75rem;font-size:0.75rem"><a href="/modello/{item['id']}/" style="font-weight:700">&larr; Scheda Tecnica {html.escape(v_name)}</a><a href="/guida/sostituzione-{item['id']}/" style="font-weight:700;color:#0f2942">Guida Sostituzione Passo-Passo &rarr;</a></div>
            </div>
        </div>
        <div class="grid-4">{get_related_grid(item, db)}</div>
    </main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>"""


def generate_brand_page(brand_info, brand_items, brands_list, din_list, tires_list, today_str):
    brand_name, brand_slug = brand_info["name"], brand_info["slug"]
    title = f"Batterie, Tergicristalli e Catene {brand_name}: Tabella Modelli ({today_str})"
    desc = f"Archivio compatibilità per i {len(brand_items)} modelli {brand_name}: batterie EFB/AGM, misure spazzole tergicristallo e pneumatici."
    table_rows = ""
    for it in brand_items:
        v_name = format_vehicle_name(it)
        table_rows += f'<tr><td style="font-weight:700"><a href="/modello/{it["id"]}/" style="color:#0f2942">{html.escape(v_name)}</a></td><td class="font-mono" style="font-weight:700">{html.escape(extract_din_short(it["codice_batteria_din"]))}</td><td class="font-mono">{html.escape(it["dimensioni_batteria_mm"])}</td><td>{html.escape(it["misure_pneumatici"])}</td><td style="text-align:right"><a href="/modello/{it["id"]}/" class="btn-sm">Scheda &rarr;</a></td></tr>'
    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(desc), f"{DOMINIO_SITO}/marca/{brand_slug}/")}</head><body>{get_navbar(today_str)}
    <section class="hero-white"><div class="wrap-5"><nav style="font-size:0.75rem;color:#78716c;margin-bottom:0.5rem"><a href="/">Catalogo</a> / <strong style="color:#0f2942">{html.escape(brand_name)}</strong></nav><h1 class="font-editorial" style="font-size:2rem;font-weight:800">Batterie e Ricambi {html.escape(brand_name)} per Modello</h1><p style="color:#57534e;font-size:0.9rem;margin-top:0.4rem">Confronto tecnico dei {len(brand_items)} modelli {html.escape(brand_name)} verificati.</p></div></section>
    <main class="wrap-5" style="padding-top:1.75rem"><div class="tbl-wrap"><div class="tbl-head"><strong style="font-size:0.75rem;text-transform:uppercase">Modelli {html.escape(brand_name)} ({len(brand_items)})</strong></div><div style="overflow-x:auto"><table class="tbl"><thead><tr><th>Modello</th><th>Batteria DIN</th><th>Misure &amp; Polo</th><th>Pneumatici</th><th></th></tr></thead><tbody>{table_rows}</tbody></table></div></div></main>{get_footer(brands_list, din_list, tires_list)}</body></html>"""


def generate_tire_hub_page(tire_entry, brands_list, din_list, tires_list, today_str):
    t_lbl, t_slug, items = tire_entry["label"], tire_entry["slug"], tire_entry["items"]
    canonical_url = f"{DOMINIO_SITO}/gomme/{t_slug}/"
    title = f"Catene da Neve e Calze Omologate {t_lbl}: Auto Compatibili e Spessore 7/9 mm ({today_str})"
    desc = f"Guida alle catene da neve 7 mm, 9 mm e calze omologate EN 16662-1 per pneumatici {t_lbl}. Elenco dei {len(items)} veicoli compatibili."
    q_7mm = urllib.parse.quote_plus(f"catene da neve 7mm {t_lbl} omologate")
    q_calze = urllib.parse.quote_plus(f"calze da neve omologate EN 16662-1 {t_lbl}")
    amz_7 = f"[https://www.amazon.it/s?k=](https://www.amazon.it/s?k=){q_7mm}&tag={AMAZON_TAG}"
    amz_c = f"[https://www.amazon.it/s?k=](https://www.amazon.it/s?k=){q_calze}&tag={AMAZON_TAG}"
    rows = "".join([f'<tr><td style="font-weight:700"><a href="/modello/{it["id"]}/" style="color:#0f2942">{html.escape(format_vehicle_name(it))}</a></td><td>{html.escape(it["categoria"])}</td><td>{html.escape(it["avviso_compatibilita"][:95])}...</td><td style="text-align:right"><a href="/modello/{it["id"]}/" class="btn-sm">Scheda &rarr;</a></td></tr>' for it in items])
    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(desc), canonical_url)}</head><body>{get_navbar(today_str)}
    <main class="wrap-4" style="padding-top:1.75rem"><div class="card card-top"><div class="card-head"><span class="badge-petrol" style="padding:3px 8px;border-radius:4px;font-size:11px">MATRICE PNEUMATICI</span><h1 class="font-editorial" style="font-size:1.75rem;font-weight:800;margin-top:0.6rem">Catene da Neve e Calze Omologate per Misura <span class="font-mono" style="color:#0f2942">{html.escape(t_lbl)}</span></h1><p style="color:#57534e;font-size:0.875rem;margin-top:0.4rem">Verifica lo spazio nel passaruota prima dell'acquisto: sulle vetture con cerchi in lega non catenabili servono catene slim da 7 mm o calze omologate EN 16662-1.</p></div>
    <div class="card-body"><div class="grid-2" style="margin-bottom:1.5rem"><a href="{amz_7}" target="_blank" rel="nofollow sponsored noopener" class="btn-amz">Catene Slim 7 mm ({html.escape(t_lbl)}) su Amazon &rarr;</a><a href="{amz_c}" target="_blank" rel="nofollow sponsored noopener" class="btn-petrol">Calze Omologate EN 16662-1 su Amazon &rarr;</a></div>
    <div class="tbl-wrap" style="margin-bottom:0"><div class="tbl-head"><strong style="font-size:0.75rem;text-transform:uppercase">Veicoli che Montano Gomme {html.escape(t_lbl)} ({len(items)})</strong></div><table class="tbl"><thead><tr><th>Veicolo</th><th>Segmento</th><th>Nota Tecnica</th><th></th></tr></thead><tbody>{rows}</tbody></table></div></div></div></main>{get_footer(brands_list, din_list, tires_list)}</body></html>"""


def generate_din_hub_page(din_entry, brands_list, din_list, tires_list, today_str):
    d_lbl, d_slug, items = din_entry["label"], din_entry["slug"], din_entry["items"]
    rep = items[0]
    canonical_url = f"{DOMINIO_SITO}/batteria/{d_slug}/"
    title = f"Batteria Auto/Moto Formato {d_lbl}: Dimensioni, Polarità e Veicoli Compatibili ({today_str})"
    desc = f"Specifiche tecniche formato batteria {d_lbl} ({rep['dimensioni_batteria_mm']}) ed elenco dei {len(items)} veicoli compatibili."
    q_din = urllib.parse.quote_plus(f"batteria {d_lbl} EFB AGM")
    amz_u = f"[https://www.amazon.it/s?k=](https://www.amazon.it/s?k=){q_din}&tag={AMAZON_TAG}"
    eby_u = f"[https://www.ebay.it/sch/i.html?_nkw=](https://www.ebay.it/sch/i.html?_nkw=){q_din}&mkcid=1&mkrid=724-53478-19255-0&siteid=101&campid={EBAY_CAMPID}&customid=din-{d_slug}&toolid=10001&mkevt=1"
    rows = "".join([f'<tr><td style="font-weight:700"><a href="/modello/{it["id"]}/" style="color:#0f2942">{html.escape(format_vehicle_name(it))}</a></td><td class="font-mono">{html.escape(it["codice_oem"])}</td><td class="font-mono">{html.escape(it["dimensioni_batteria_mm"])}</td><td style="text-align:right"><a href="/modello/{it["id"]}/" class="btn-sm">Scheda &rarr;</a></td></tr>' for it in items])
    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(desc), canonical_url)}</head><body>{get_navbar(today_str)}
    <main class="wrap-4" style="padding-top:1.75rem"><div class="card card-top"><div class="card-head"><span class="badge-petrol" style="padding:3px 8px;border-radius:4px;font-size:11px">ARCHIVIO FORMATO DIN</span><h1 class="font-editorial" style="font-size:1.75rem;font-weight:800;margin-top:0.6rem">Batteria Formato <span class="font-mono" style="color:#0f2942">{html.escape(d_lbl)}</span></h1><p style="color:#57534e;font-size:0.875rem;margin-top:0.4rem">Ingombro standard: <strong>{html.escape(rep['dimensioni_batteria_mm'])}</strong> &middot; Compatibile con {len(items)} veicoli verificati.</p></div>
    <div class="card-body"><div class="grid-2" style="margin-bottom:1.5rem"><a href="{amz_u}" target="_blank" rel="nofollow sponsored noopener" class="btn-amz">Cerca Batteria {html.escape(d_lbl)} su Amazon.it &rarr;</a><a href="{eby_u}" target="_blank" rel="nofollow sponsored noopener" class="btn-eby">Confronta su eBay.it &rarr;</a></div>
    <div class="tbl-wrap" style="margin-bottom:0"><div class="tbl-head"><strong style="font-size:0.75rem;text-transform:uppercase">Veicoli Compatibili ({len(items)})</strong></div><table class="tbl"><thead><tr><th>Veicolo</th><th>Codice OEM</th><th>Misure Vano</th><th></th></tr></thead><tbody>{rows}</tbody></table></div></div></div></main>{get_footer(brands_list, din_list, tires_list)}</body></html>"""


def generate_category_page(cat_slug, cat_meta, cat_items, brands_list, din_list, tires_list, today_str):
    title = f"{cat_meta['name']} - Archivio Tecnico {today_str}"
    cards = "".join([f'<div class="m-card"><div><div style="display:flex;justify-content:space-between"><span class="badge" style="font-size:10px">{html.escape(it["marca"])}</span><span class="font-mono" style="font-size:11px;color:#78716c">{html.escape(it["fascia_prezzo_batteria"])}</span></div><h2 style="font-size:0.95rem;font-weight:800;margin-top:0.55rem">{html.escape(format_vehicle_name(it))}</h2><p class="font-mono" style="font-size:0.75rem;color:#57534e;margin-top:0.3rem">Batteria: <strong>{html.escape(extract_din_short(it["codice_batteria_din"]))}</strong></p><p style="font-size:0.75rem;color:#78716c;margin-top:0.2rem">Gomme: {html.escape(it["misure_pneumatici"])}</p></div><div style="margin-top:0.85rem;padding-top:0.7rem;border-top:1px solid #e2dfd7;display:flex;justify-content:space-between;align-items:center"><a href="/modello/{it["id"]}/" class="btn-petrol" style="padding:0.45rem 0.75rem;font-size:0.75rem">Scheda &rarr;</a><a href="/guida/sostituzione-{it["id"]}/" style="font-size:0.75rem;color:#57534e">Guida</a></div></div>' for it in cat_items])
    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(cat_meta['desc']), f"{DOMINIO_SITO}/categoria/{cat_slug}/")}</head><body>{get_navbar(today_str)}
    <section class="hero-white"><div class="wrap-5"><nav style="font-size:0.75rem;color:#78716c;margin-bottom:0.5rem"><a href="/">Catalogo</a> / <strong style="color:#0f2942">{cat_meta['short']}</strong></nav><h1 class="font-editorial" style="font-size:2rem;font-weight:800">{cat_meta['name']}</h1><p style="color:#57534e;font-size:0.9rem;margin-top:0.4rem">{cat_meta['desc']} ({len(cat_items)} veicoli).</p></div></section>
    <main class="wrap-5" style="padding-top:1.75rem"><div class="grid-3">{cards}</div></main>{get_footer(brands_list, din_list, tires_list)}</body></html>"""


def generate_problem_hub_page(prob_slug, prob_meta, db, brands_list, din_list, tires_list, today_str):
    canonical_url = f"{DOMINIO_SITO}/problema/{prob_slug}/"
    title = f"{prob_meta['title']} ({today_str}) - {NOME_PORTALE}"
    rows = "".join([f'<tr><td style="font-weight:700"><a href="/modello/{it["id"]}/" style="color:#0f2942">{html.escape(format_vehicle_name(it))}</a></td><td class="font-mono">{html.escape(extract_din_short(it["codice_batteria_din"]))}</td><td>{html.escape(it["misure_pneumatici"])}</td><td style="text-align:right"><a href="/modello/{it["id"]}/" class="btn-sm">Scheda &rarr;</a></td></tr>' for it in db[:80]])
    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(prob_meta['desc']), canonical_url)}</head><body>{get_navbar(today_str)}
    <section class="hero-white"><div class="wrap-5"><span class="badge-red" style="padding:3px 8px;border-radius:4px;font-size:11px">GUIDA TECNICA</span><h1 class="font-editorial" style="font-size:1.95rem;font-weight:800;margin-top:0.6rem">{html.escape(prob_meta['title'])}</h1><p style="color:#57534e;font-size:0.9rem;margin-top:0.45rem;max-width:48rem">{html.escape(prob_meta['desc'])}</p></div></section>
    <main class="wrap-5" style="padding-top:1.75rem"><div class="tbl-wrap"><div class="tbl-head"><strong style="font-size:0.75rem;text-transform:uppercase">Veicoli Verificati ({len(db)})</strong></div><div style="overflow-x:auto"><table class="tbl"><thead><tr><th>Veicolo</th><th>Batteria</th><th>Pneumatici</th><th></th></tr></thead><tbody>{rows}</tbody></table></div></div></main>{get_footer(brands_list, din_list, tires_list)}</body></html>"""


def generate_static_pages(brands_map, brands_list, din_list, tires_list, total_models, today_str):
    for folder, fname, content in [
        ("metodo-di-verifica", "index.html", f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(f"Protocollo di Verifica Tecnica - {NOME_PORTALE}", "Come verifichiamo sigle DIN, polarità, attacchi tergicristallo e misure pneumatici.", f"{DOMINIO_SITO}/metodo-di-verifica/")}</head><body>{get_navbar(today_str)}<main class="wrap-4" style="padding-top:2rem"><div class="card card-top card-body" style="font-size:0.875rem;color:#57534e;line-height:1.65"><h1 class="font-editorial" style="font-size:1.85rem;color:#141413;margin-bottom:0.5rem">Protocollo di Verifica Tecnica {NOME_PORTALE}</h1><p style="margin-bottom:1rem">Archivio attivo: <strong>{total_models} veicoli verificati</strong> (aggiornato al {today_str}). Ogni scheda incrocia norme dimensionali europee DIN/EN, posizione dei poli, tecnologie EFB/AGM per Start&amp;Stop e ingombri passaruota.</p><div class="box-ok"><strong style="color:#14532d">Segnalazioni tecniche:</strong> <a href="mailto:{CONTACT_EMAIL}" class="font-mono" style="text-decoration:underline">{CONTACT_EMAIL}</a></div></div></main>{get_footer(brands_list, din_list, tires_list)}</body></html>"""),
        ("privacy-e-note-legali", "index.html", f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(f"Privacy Policy e Note Legali - {NOME_PORTALE}", "Informativa privacy, uso descrittivo marchi e trasparenza affiliazione.", f"{DOMINIO_SITO}/privacy-e-note-legali/")}</head><body>{get_navbar(today_str)}<main class="wrap-4" style="padding-top:2rem"><div class="card card-top card-body" style="font-size:0.875rem;color:#57534e;line-height:1.65"><h1 class="font-editorial" style="font-size:1.85rem;color:#141413;margin-bottom:0.75rem">Privacy Policy e Note Legali</h1><div class="box-amber" style="margin-bottom:1rem"><strong style="color:#78350f">In qualità di Affiliato Amazon io ricevo un guadagno dagli acquisti idonei.</strong> Il portale partecipa inoltre al programma eBay Partner Network senza sovrapprezzo per l'utente.</div><p style="margin-bottom:0.75rem">I marchi automobilistici e motociclistici citati appartengono ai rispettivi proprietari e sono utilizzati esclusivamente a scopo descrittivo per identificare la compatibilità dei ricambi ai sensi dell'Art. 21 del Codice della Proprietà Industriale.</p><p>La navigazione avviene senza registrazione né cookie di profilazione proprietari.</p></div></main>{get_footer(brands_list, din_list, tires_list)}</body></html>"""),
        ("", "404.html", f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(f"Pagina Non Trovata (404) - {NOME_PORTALE}", "Cerca il veicolo nel catalogo aggiornato.", f"{DOMINIO_SITO}/404.html", '<meta name="robots" content="noindex">')}</head><body>{get_navbar(today_str)}<main class="wrap-4" style="padding-top:2.5rem"><div class="card card-err card-body" style="text-align:center"><span class="badge-red" style="padding:3px 8px;border-radius:4px;font-size:11px">ERRORE 404</span><h1 class="font-editorial" style="font-size:1.75rem;margin:0.75rem 0 0.4rem">Scheda Veicolo Non Trovata</h1><p style="color:#57534e;font-size:0.875rem;margin-bottom:1.25rem">Torna all'indice generale per cercare marca, modello o misura pneumatico.</p><a href="/" class="btn-petrol" style="display:inline-flex">Vai alla Ricerca Catalogo &rarr;</a></div></main>{get_footer(brands_list, din_list, tires_list)}</body></html>""")
    ]:
        out_dir = os.path.join(OUTPUT_DIR, folder) if folder else OUTPUT_DIR
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, fname), "w", encoding="utf-8") as f:
            f.write(content)

    sections = ""
    for b in brands_list:
        lis = "".join([f'<li style="padding:0.45rem 0;border-bottom:1px solid #e2dfd7;display:flex;flex-wrap:wrap;justify-content:space-between;gap:0.5rem;font-size:0.8rem"><a href="/modello/{it["id"]}/" style="font-weight:700">{html.escape(format_vehicle_name(it))} <span class="font-mono" style="color:#78716c">({html.escape(extract_din_short(it["codice_batteria_din"]))})</span></a><span><a href="/diagnosi/errori-{it["id"]}/" style="color:#c83218;margin-right:0.75rem">Diagnosi</a><a href="/guida/sostituzione-{it["id"]}/" style="color:#0f2942">Guida &rarr;</a></span></li>' for it in brands_map[b["slug"]]["items"]])
        sections += f'<div class="card card-body" style="margin-bottom:1rem"><div style="display:flex;justify-content:space-between;padding-bottom:0.6rem;border-bottom:1px solid #e2dfd7;margin-bottom:0.4rem"><h2 style="font-size:1rem;font-weight:800"><a href="/marca/{b["slug"]}/">{html.escape(b["name"])}</a></h2><span class="badge">{b["count"]} veicoli</span></div><ul>{lis}</ul></div>'
    map_dir = os.path.join(OUTPUT_DIR, "mappa-completa")
    os.makedirs(map_dir, exist_ok=True)
    with open(os.path.join(map_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(f"Mappa Completa Catalogo ({today_str}) - {NOME_PORTALE}", "Indice completo di auto, moto, batterie DIN e misure pneumatici.", f"{DOMINIO_SITO}/mappa-completa/")}</head><body>{get_navbar(today_str)}<section class="hero-white"><div class="wrap-5"><h1 class="font-editorial" style="font-size:2rem;font-weight:800">Indice Completo Veicoli, Batterie DIN e Misure Pneumatici</h1></div></section><main class="wrap-5" style="padding-top:1.75rem">{sections}</main>{get_footer(brands_list, din_list, tires_list)}</body></html>""")


def render_vehicle_card(item, mode="default"):
    cat_g = get_cat_group(item["categoria"])
    b_slug = slugify(item["marca"])
    v_name = format_vehicle_name(item)
    din_s = extract_din_short(item["codice_batteria_din"])
    search_blob = html.escape(f"{v_name.lower()} {din_s.lower()} {item['codice_oem'].lower()} {item['misure_pneumatici'].lower()} {item['categoria'].lower()}")
    if mode == "hot":
        rb = '<span class="badge badge-red-soft" style="font-size:10px">Più Cercato</span>'
        cls = "m-card"
    elif mode == "new":
        rb = '<span class="badge badge-ok" style="font-size:10px">Nuovo</span>'
        cls = "m-card"
    else:
        rb = f'<span class="font-mono" style="font-size:11px;color:#78716c">{html.escape(item["fascia_prezzo_batteria"])}</span>'
        cls = "m-card model-card"
    return f'<a href="/modello/{item["id"]}/" class="{cls}" data-cat="{cat_g}" data-brand="{b_slug}" data-search="{search_blob}"><div><div style="display:flex;justify-content:space-between;gap:0.4rem;margin-bottom:0.55rem"><span class="badge" style="font-size:10px">{html.escape(item["marca"])}</span>{rb}</div><h3 style="font-size:0.95rem;font-weight:800;line-height:1.3">{html.escape(v_name)}</h3><p style="font-size:0.75rem;color:#78716c;margin-top:0.2rem">{html.escape(item["categoria"])}</p></div><div style="margin-top:0.85rem;padding-top:0.7rem;border-top:1px solid #e2dfd7"><div style="display:flex;justify-content:space-between;font-size:0.75rem;margin-bottom:0.35rem"><span style="color:#78716c">Batteria:</span><span class="font-mono" style="font-weight:700">{html.escape(din_s)}</span></div><div style="display:flex;justify-content:space-between;font-size:0.75rem;font-weight:700;color:#0f2942"><span>Scheda &amp; misure</span><span>&rarr;</span></div></div></a>'


def generate_index_page(db, brands_list, din_list, tires_list, today_str):
    recent_cards = "".join([render_vehicle_card(it, "new") for it in reversed(db[-6:])])
    hot_cards = "".join([render_vehicle_card(it, "hot") for it in [x for x in db if any(k in format_vehicle_name(x).lower() for k in BESTSELLER_KEYWORDS)][:12]])
    all_cards = "".join([render_vehicle_card(it, "default") for it in db])
    brand_pills = "".join([f'<a href="/marca/{b["slug"]}/" class="btn-sm">{html.escape(b["name"])} ({b["count"]})</a>' for b in brands_list[:12]])
    brand_opts = "".join([f'<option value="{b["slug"]}">{html.escape(b["name"])} ({b["count"]})</option>' for b in sorted(brands_list, key=lambda x: x["name"].lower())])
    tire_pills = "".join([f'<a href="/gomme/{t["slug"]}/" class="btn-sm font-mono" style="color:#0f2942">{html.escape(t["label"])}</a>' for t in tires_list[:8]])

    schema_ctx = "https" + "://schema.org"
    ws_schema = json.dumps({"@context": schema_ctx, "@type": "WebSite", "name": NOME_PORTALE, "url": f"{DOMINIO_SITO}/", "inLanguage": "it-IT"}, ensure_ascii=False)
    extra = f'<link rel="alternate" type="application/rss+xml" title="{NOME_PORTALE} RSS" href="{DOMINIO_SITO}/feed.xml"><script type="application/ld+json">{ws_schema}</script>'
    head = get_head_assets(f"Batterie Auto, Tergicristalli e Catene da Neve ({today_str}) - Verifica Compatibilità | {NOME_PORTALE}", "Archivio tecnico indipendente di batterie EFB/AGM, spazzole tergicristallo e catene da neve per auto, SUV e moto.", f"{DOMINIO_SITO}/", extra)

    return f"""<!DOCTYPE html><html lang="it"><head>{head}</head><body>{get_navbar(today_str)}
    <section class="hero-band"><div class="wrap-5">
        <div style="display:flex;flex-wrap:wrap;gap:0.45rem;margin-bottom:0.85rem"><span class="badge-petrol" style="padding:3px 8px;border-radius:4px;font-size:11px">ARCHIVIO TECNICO AUTO &amp; MOTO</span><span class="badge font-mono">{len(db)} VEICOLI &middot; {len(din_list)} FORMATI DIN</span></div>
        <h1 class="font-editorial" style="font-size:2.1rem;font-weight:800;max-width:46rem;line-height:1.15">Batterie, Tergicristalli e Catene da Neve: verifica la sigla esatta per la tua auto.</h1>
        <p style="color:#57534e;font-size:0.95rem;margin-top:0.65rem;max-width:42rem">Dimensioni vano batteria in millimetri, polarità, tecnologia EFB o AGM per Start&amp;Stop, attacchi tergicristallo e catene 7 mm per cerchi non catenabili.</p>
        <div style="max-width:44rem;margin-top:1.25rem"><input type="text" id="searchInput" onkeyup="filterModels()" placeholder="Cerca auto, moto, batteria o misura gomma (es. Fiat Panda, Golf 7, 205/55 R16, L2 60Ah, Honda SH)..." style="width:100%;padding:0.85rem 1rem;border-radius:0.5rem;background:#fff;border:2px solid #0f2942;font-size:0.95rem;font-weight:500"></div>
        <div style="display:flex;flex-wrap:wrap;gap:0.4rem;margin-top:0.9rem;align-items:center"><span style="font-size:10px;font-weight:700;text-transform:uppercase;color:#78716c">Costruttori:</span>{brand_pills}</div>
        <div style="display:flex;flex-wrap:wrap;gap:0.4rem;margin-top:0.5rem;align-items:center"><span style="font-size:10px;font-weight:700;text-transform:uppercase;color:#78716c">Misure Gomme:</span>{tire_pills}</div>
    </div></section>

    <main class="wrap-5" style="padding-top:2rem">
        <section id="recentSection" style="margin-bottom:2.25rem">
            <div style="display:flex;justify-content:space-between;align-items:flex-end;margin-bottom:0.85rem"><div><span class="font-mono" style="font-size:10px;font-weight:700;color:#15803d;text-transform:uppercase">Aggiornamento Quotidiano</span><h2 class="font-editorial" style="font-size:1.3rem;font-weight:800">Ultimi Veicoli Inseriti e Verificati</h2></div><a href="/mappa-completa/" style="font-size:0.75rem;font-weight:700;color:#0f2942">Indice alfabetico &rarr;</a></div>
            <div class="grid-3">{recent_cards}</div>
        </section>

        <section id="bestsellerSection" style="margin-bottom:2.25rem;padding-top:1.5rem;border-top:1px solid #e2dfd7">
            <div style="display:flex;justify-content:space-between;align-items:flex-end;margin-bottom:0.85rem"><div><span class="font-mono" style="font-size:10px;font-weight:700;color:#c83218;text-transform:uppercase">Più Diffusi in Italia</span><h2 class="font-editorial" style="font-size:1.3rem;font-weight:800">Modelli Bestseller ad Alta Richiesta</h2></div><a href="#catalogoCompleto" style="font-size:0.75rem;font-weight:700;color:#0f2942">Tutti i {len(db)} veicoli &darr;</a></div>
            <div class="grid-3">{hot_cards}</div>
        </section>

        <section id="catalogoCompleto" style="padding-top:1.5rem;border-top:1px solid #e2dfd7">
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.75rem;margin-bottom:1rem">
                <div><h2 class="font-editorial" style="font-size:1.3rem;font-weight:800">Catalogo Completo Auto, SUV e Moto</h2><p id="resultsCounter" class="font-mono" style="font-size:0.75rem;color:#78716c">Visualizzati: {len(db)} veicoli</p></div>
                <div><label for="brandSelect" style="font-size:0.75rem;font-weight:700;margin-right:0.35rem">Marca:</label><select id="brandSelect" onchange="filterModels()" style="font-size:0.75rem;font-weight:700;background:#fff;border:1px solid #e2dfd7;border-radius:0.25rem;padding:0.45rem 0.65rem"><option value="all">Tutte ({len(brands_list)})</option>{brand_opts}</select></div>
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:0.45rem;margin-bottom:1.15rem">
                <button type="button" onclick="setCategory('all',this)" class="cat-btn btn-petrol" style="padding:0.45rem 0.8rem;font-size:0.75rem">Tutti ({len(db)})</button>
                <button type="button" onclick="setCategory('utilitarie-e-citycar',this)" class="cat-btn btn-sm" style="padding:0.45rem 0.8rem">Utilitarie &amp; Citycar</button>
                <button type="button" onclick="setCategory('berline-e-compatte',this)" class="cat-btn btn-sm" style="padding:0.45rem 0.8rem">Berline &amp; Compatte</button>
                <button type="button" onclick="setCategory('suv-e-crossover',this)" class="cat-btn btn-sm" style="padding:0.45rem 0.8rem">SUV &amp; Crossover</button>
                <button type="button" onclick="setCategory('auto-ibride',this)" class="cat-btn btn-sm" style="padding:0.45rem 0.8rem">Auto Ibride</button>
                <button type="button" onclick="setCategory('moto-e-scooter',this)" class="cat-btn btn-sm" style="padding:0.45rem 0.8rem">Moto &amp; Scooter</button>
            </div>
            <div id="modelsGrid" class="grid-3">{all_cards}</div>
        </section>
    </main>
    {get_footer(brands_list, din_list, tires_list)}
    <script>
    let currentCat='all';
    function setCategory(c,btn){{currentCat=c;document.querySelectorAll('.cat-btn').forEach(b=>{{b.className='cat-btn btn-sm';b.style.padding='0.45rem 0.8rem';}});btn.className='cat-btn btn-petrol';btn.style.padding='0.45rem 0.8rem';btn.style.fontSize='0.75rem';filterModels();}}
    function filterModels(){{const q=document.getElementById('searchInput').value.toLowerCase().trim(),bs=document.getElementById('brandSelect').value,ex=(q===''&&currentCat==='all'&&bs==='all')?'block':'none';document.getElementById('bestsellerSection').style.display=ex;document.getElementById('recentSection').style.display=ex;let v=0;document.querySelectorAll('#modelsGrid .model-card').forEach(c=>{{const ok=c.getAttribute('data-search').includes(q)&&(currentCat==='all'||c.getAttribute('data-cat')===currentCat)&&(bs==='all'||c.getAttribute('data-brand')===bs);c.style.display=ok?'flex':'none';if(ok)v++;}});document.getElementById('resultsCounter').textContent='Visualizzati: '+v+' veicoli';}}
    </script></body></html>"""


def write_urlset_xml(filepath, entries):
    ns = "http" + "://www.sitemaps.org/schemas/sitemap/0.9"
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="{ns}">\n{"".join(entries)}\n</urlset>')


def generate_pinterest_cover_png(filepath):
    w, h = 1000, 1500
    c_petrol = bytes((15, 41, 66))
    c_grid = bytes((22, 53, 92))
    c_paper = bytes((246, 245, 240))
    c_vermilion = bytes((200, 50, 24))
    c_sky = bytes((125, 211, 252))
    c_ink = bytes((20, 20, 19))
    c_stone = bytes((226, 223, 215))
    c_green = bytes((21, 128, 61))

    rows = [bytearray(c_petrol * w) for _ in range(h)]

    def fill_rect(x0, y0, x1, y1, color_b):
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
        if x1 <= x0 or y1 <= y0:
            return
        span = color_b * (x1 - x0)
        for y in range(y0, y1):
            rows[y][x0 * 3:x1 * 3] = span

    for gx in range(0, w, 50):
        fill_rect(gx, 0, gx + 2, h, c_grid)
    for gy in range(0, h, 50):
        fill_rect(0, gy, w, gy + 2, c_grid)

    fill_rect(0, 0, w, 24, c_vermilion)
    fill_rect(0, h - 24, w, h, c_vermilion)
    fill_rect(90, 140, 910, 1360, c_paper)
    fill_rect(90, 140, 910, 156, c_vermilion)

    fill_rect(260, 320, 740, 620, c_petrol)
    fill_rect(280, 340, 720, 600, c_grid)
    fill_rect(330, 292, 410, 320, c_sky)
    fill_rect(590, 292, 670, 320, c_vermilion)
    fill_rect(340, 410, 480, 530, c_sky)
    fill_rect(520, 410, 660, 530, c_paper)

    font_5x7 = {
        "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
        "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
        "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
        "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
        "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
        "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
        "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
        "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
        "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
        "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
        "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
        "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
        "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
        "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
        "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
        "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
        "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
        "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
        ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
        " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
    }

    def draw_centered_text(text, y_top, scale, color_b):
        chars = [c for c in text.upper() if c in font_5x7]
        if not chars:
            return
        total_w = len(chars) * (6 * scale) - scale
        x_cursor = (w - total_w) // 2
        for ch in chars:
            glyph = font_5x7[ch]
            for r_idx, row_bits in enumerate(glyph):
                for c_idx, bit in enumerate(row_bits):
                    if bit == "1":
                        px0, py0 = x_cursor + c_idx * scale, y_top + r_idx * scale
                        fill_rect(px0, py0, px0 + scale, py0 + scale, color_b)
            x_cursor += 6 * scale

    draw_centered_text("RICAMBIAUTO", 710, 12, c_ink)
    draw_centered_text("CHECK OEM", 815, 11, c_vermilion)
    fill_rect(180, 930, 820, 936, c_stone)
    draw_centered_text("ARCHIVIO AUTO E MOTO", 985, 6, c_petrol)
    draw_centered_text("COMPATIBILITA VERIFICATA", 1070, 5, c_green)
    fill_rect(180, 1160, 820, 1250, c_petrol)
    draw_centered_text("RICAMBIAUTOCHECK.IT", 1188, 5, c_paper)

    raw_data = b"".join(b"\x00" + bytes(r) for r in rows)
    compressed = zlib.compress(raw_data, level=6)

    def png_chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    with open(filepath, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr) + png_chunk(b"IDAT", compressed) + png_chunk(b"IEND", b""))


def ping_indexnow(url_list):
    host = DOMINIO_SITO.replace("https://", "").replace("http://", "").strip("/")
    payload = {"host": host, "key": INDEXNOW_KEY, "keyLocation": f"{DOMINIO_SITO}/{INDEXNOW_KEY}.txt", "urlList": url_list[:10000]}
    try:
        res = requests.post(INDEXNOW_ENDPOINT, json=payload, timeout=15)
        print(f"[IndexNow] Ping inviato per {len(url_list)} URL -> HTTP {res.status_code}")
    except Exception as e:
        print(f"[IndexNow] Avviso: {e}")


def write_dir_html(rel_dir, html_content):
    target_dir = os.path.join(OUTPUT_DIR, rel_dir) if rel_dir else OUTPUT_DIR
    os.makedirs(target_dir, exist_ok=True)
    with open(os.path.join(target_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(html_content)


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    today_str = datetime.now().strftime("%d/%m/%Y")
    today_iso = datetime.now().strftime("%Y-%m-%d")
    rss_date = datetime.now().strftime("%a, %d %b %Y 03:00:00 +0000")

    cover_filename = "pinterest-cover.png"
    cover_path = os.path.join(OUTPUT_DIR, cover_filename)
    generate_pinterest_cover_png(cover_path)
    cover_size = os.path.getsize(cover_path)
    cover_url = f"{DOMINIO_SITO}/{cover_filename}"

    with open(DB_FILE, "r", encoding="utf-8") as f:
        db = json.load(f)

    brands_map, din_map, tires_map = {}, {}, {}
    cats_map = {k: [] for k in CATEGORIES_META}

    for item in db:
        b_name = item["marca"].split("/")[0].strip()
        b_slug = slugify(b_name)
        brands_map.setdefault(b_slug, {"name": b_name, "slug": b_slug, "items": []})["items"].append(item)
        cats_map[get_cat_group(item["categoria"])].append(item)

        d_slug, d_label = extract_din_group_slug(item["codice_batteria_din"])
        d_entry = din_map.setdefault(d_slug, {"label": d_label, "slug": d_slug, "items": []})
        if item not in d_entry["items"]:
            d_entry["items"].append(item)

        for t in extract_tire_sizes(item["misure_pneumatici"]):
            t_entry = tires_map.setdefault(t["slug"], {"label": t["label"], "slug": t["slug"], "items": []})
            if item not in t_entry["items"]:
                t_entry["items"].append(item)

    brands_list = sorted([{"name": v["name"], "slug": v["slug"], "count": len(v["items"])} for v in brands_map.values()], key=lambda x: x["count"], reverse=True)
    din_list = sorted([{"label": v["label"], "slug": v["slug"], "count": len(v["items"])} for v in din_map.values()], key=lambda x: (-x["count"], x["label"]))
    tires_list = sorted([{"label": v["label"], "slug": v["slug"], "count": len(v["items"])} for v in tires_map.values()], key=lambda x: (-x["count"], x["label"]))

    candidate_models = discover_gemini_models()
    ai_calls, stop_reason, start_t, db_dirty = 0, "", time.time(), False

    for item in db:
        ed = get_editorial_content(item)
        if not item.get("nota_tecnica_ai") or not item.get("faq_ai") or not item.get("guida_passi_ai"):
            item["nota_tecnica_ai"] = ed["nota_tecnica"]
            item["sintomo_guasto_ai"] = ed["sintomo_guasto"]
            item["faq_ai"] = ed["faq"]
            item["guida_passi_ai"] = ed["guida_passi"]
            db_dirty = True

        if (not item.get("ai_enriched", False)) and ai_calls < MAX_AI_CALLS_PER_RUN and candidate_models and not stop_reason:
            if time.time() - start_t > MAX_AI_SECONDS:
                stop_reason = "timeout"
            else:
                ai_res, status = call_gemini_ai(item, candidate_models)
                if status == "ok" and ai_res and "nota_tecnica" in ai_res and "faq" in ai_res and "guida_passi" in ai_res:
                    item["nota_tecnica_ai"] = sanitize_prose(ai_res["nota_tecnica"])
                    item["sintomo_guasto_ai"] = sanitize_prose(ai_res.get("sintomo_guasto", ed["sintomo_guasto"]))
                    item["faq_ai"] = [{"q": sanitize_prose(x["q"]), "a": sanitize_prose(x["a"])} for x in ai_res["faq"]]
                    item["guida_passi_ai"] = [{"name": sanitize_prose(s["name"]), "text": sanitize_prose(s["text"])} for s in ai_res["guida_passi"]]
                    item["ai_enriched"] = True
                    ai_calls += 1
                    db_dirty = True
                elif status == "rate_limit":
                    stop_reason = "429"

        write_dir_html(f"modello/{item['id']}", generate_model_page(item, db, brands_list, din_list, tires_list, din_map, today_str))
        write_dir_html(f"guida/sostituzione-{item['id']}", generate_guide_page(item, db, brands_list, din_list, tires_list, today_str))
        write_dir_html(f"diagnosi/errori-{item['id']}", generate_diagnosis_page(item, db, brands_list, din_list, tires_list, today_str))

    if db_dirty:
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(db, f, ensure_ascii=False, indent=2)

    for b_slug, b_data in brands_map.items():
        write_dir_html(f"marca/{b_slug}", generate_brand_page(b_data, b_data["items"], brands_list, din_list, tires_list, today_str))
    for c_slug, c_meta in CATEGORIES_META.items():
        write_dir_html(f"categoria/{c_slug}", generate_category_page(c_slug, c_meta, cats_map[c_slug], brands_list, din_list, tires_list, today_str))
    for p_slug, p_meta in PROBLEM_HUBS.items():
        write_dir_html(f"problema/{p_slug}", generate_problem_hub_page(p_slug, p_meta, db, brands_list, din_list, tires_list, today_str))
    for d_slug, d_data in din_map.items():
        write_dir_html(f"batteria/{d_slug}", generate_din_hub_page(d_data, brands_list, din_list, tires_list, today_str))
    for t_slug, t_data in tires_map.items():
        write_dir_html(f"gomme/{t_slug}", generate_tire_hub_page(t_data, brands_list, din_list, tires_list, today_str))

    generate_static_pages(brands_map, brands_list, din_list, tires_list, len(db), today_str)
    write_dir_html("", generate_index_page(db, brands_list, din_list, tires_list, today_str))

    all_urls = [f"{DOMINIO_SITO}/", f"{DOMINIO_SITO}/mappa-completa/", f"{DOMINIO_SITO}/metodo-di-verifica/", f"{DOMINIO_SITO}/privacy-e-note-legali/"]
    xml_pagine = [f"<url><loc>{u}</loc><lastmod>{today_iso}</lastmod><priority>0.9</priority></url>" for u in all_urls]
    xml_veicoli, xml_guide_diag, xml_hubs, rss_items, llms_lines = [], [], [], [], []

    for c_slug in CATEGORIES_META:
        u = f"{DOMINIO_SITO}/categoria/{c_slug}/"
        all_urls.append(u)
        xml_pagine.append(f"<url><loc>{u}</loc><lastmod>{today_iso}</lastmod><priority>0.9</priority></url>")
    for p_slug in PROBLEM_HUBS:
        u = f"{DOMINIO_SITO}/problema/{p_slug}/"
        all_urls.append(u)
        xml_pagine.append(f"<url><loc>{u}</loc><lastmod>{today_iso}</lastmod><priority>0.85</priority></url>")
    for b in brands_list:
        u = f"{DOMINIO_SITO}/marca/{b['slug']}/"
        all_urls.append(u)
        xml_pagine.append(f"<url><loc>{u}</loc><lastmod>{today_iso}</lastmod><priority>0.85</priority></url>")
    for d in din_list:
        u = f"{DOMINIO_SITO}/batteria/{d['slug']}/"
        all_urls.append(u)
        xml_hubs.append(f"<url><loc>{u}</loc><lastmod>{today_iso}</lastmod><priority>0.8</priority></url>")
    for t in tires_list:
        u = f"{DOMINIO_SITO}/gomme/{t['slug']}/"
        all_urls.append(u)
        xml_hubs.append(f"<url><loc>{u}</loc><lastmod>{today_iso}</lastmod><priority>0.8</priority></url>")

    for item in db:
        p_u = f"{DOMINIO_SITO}/modello/{item['id']}/"
        g_u = f"{DOMINIO_SITO}/guida/sostituzione-{item['id']}/"
        d_u = f"{DOMINIO_SITO}/diagnosi/errori-{item['id']}/"
        all_urls.extend([p_u, g_u, d_u])
        xml_veicoli.append(f"<url><loc>{p_u}</loc><lastmod>{today_iso}</lastmod><priority>0.85</priority></url>")
        xml_guide_diag.append(f"<url><loc>{g_u}</loc><lastmod>{today_iso}</lastmod><priority>0.75</priority></url>")
        xml_guide_diag.append(f"<url><loc>{d_u}</loc><lastmod>{today_iso}</lastmod><priority>0.75</priority></url>")
        v_name = format_vehicle_name(item)
        din_s = extract_din_short(item["codice_batteria_din"])
        rss_items.append(
            f'<item><title>{html.escape(f"Batteria e Ricambi {v_name} ({din_s})")}</title>'
            f'<link>{p_u}</link><guid>{p_u}</guid><pubDate>{rss_date}</pubDate>'
            f'<description>{html.escape(item["nota_tecnica_ai"])}</description>'
            f'<enclosure url="{cover_url}" length="{cover_size}" type="image/png" />'
            f'<media:content url="{cover_url}" type="image/png" medium="image" width="1000" height="1500" /></item>'
        )
        llms_lines.append(f"- [{v_name}]({p_u}): Batteria `{din_s}`, misure `{item['dimensioni_batteria_mm']}`, gomme `{item['misure_pneumatici']}`.")

    write_urlset_xml(os.path.join(OUTPUT_DIR, "sitemap-pagine.xml"), xml_pagine)
    write_urlset_xml(os.path.join(OUTPUT_DIR, "sitemap-veicoli.xml"), xml_veicoli)
    write_urlset_xml(os.path.join(OUTPUT_DIR, "sitemap-guide-diagnosi.xml"), xml_guide_diag)
    write_urlset_xml(os.path.join(OUTPUT_DIR, "sitemap-gomme-batterie.xml"), xml_hubs)

    s_ns = "http" + "://www.sitemaps.org/schemas/sitemap/0.9"
    subs = ["sitemap-pagine.xml", "sitemap-veicoli.xml", "sitemap-guide-diagnosi.xml", "sitemap-gomme-batterie.xml"]
    with open(os.path.join(OUTPUT_DIR, "sitemap.xml"), "w", encoding="utf-8") as out:
        out.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="{s_ns}">\n' + "".join([f"<sitemap><loc>{DOMINIO_SITO}/{s}</loc><lastmod>{today_iso}</lastmod></sitemap>" for s in subs]) + "\n</sitemapindex>")

    with open(os.path.join(OUTPUT_DIR, "feed.xml"), "w", encoding="utf-8") as out:
        out.write(
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/">'
            f'<channel><title>{html.escape(NOME_PORTALE)}</title><link>{DOMINIO_SITO}/</link>'
            f'<description>Archivio tecnico compatibilità batterie, tergicristalli e catene auto e moto.</description>'
            f'<image><url>{cover_url}</url><title>{html.escape(NOME_PORTALE)}</title><link>{DOMINIO_SITO}/</link></image>'
            f'{"".join(rss_items)}</channel></rss>'
        )

    llms_intro = f"# {NOME_PORTALE} ({DOMINIO_SITO})\n> Archivio tecnico italiano indipendente di batterie DIN/EFB/AGM, spazzole tergicristallo e catene da neve per auto, SUV e moto.\n\n## Categorie\n" + "\n".join([f"- [{m['short']}]({DOMINIO_SITO}/categoria/{s}/): {m['desc']}" for s, m in CATEGORIES_META.items()])
    with open(os.path.join(OUTPUT_DIR, "llms.txt"), "w", encoding="utf-8") as out:
        out.write(llms_intro + "\n\n## Veicoli Principali\n" + "\n".join(llms_lines[:60]))
    with open(os.path.join(OUTPUT_DIR, "llms-full.txt"), "w", encoding="utf-8") as out:
        out.write(llms_intro + "\n\n## Catalogo Completo Verificato\n" + "\n".join(llms_lines))

    with open(os.path.join(OUTPUT_DIR, "robots.txt"), "w", encoding="utf-8") as out:
        out.write(f"User-agent: *\nAllow: /\nSitemap: {DOMINIO_SITO}/sitemap.xml\n")
    with open(os.path.join(OUTPUT_DIR, f"{INDEXNOW_KEY}.txt"), "w", encoding="utf-8") as out:
        out.write(INDEXNOW_KEY)
    with open(os.path.join(OUTPUT_DIR, "_redirects"), "w", encoding="utf-8") as out:
        out.write("[https://ricambi-auto.pages.dev/](https://ricambi-auto.pages.dev/)* [https://ricambiautocheck.it/:splat](https://ricambiautocheck.it/:splat) 301\n")

    ping_indexnow(all_urls)
    print(f"Portale ricambiautocheck.it v1.0 generato: {len(all_urls)} pagine pulite senza .html!")


if __name__ == "__main__":
    main()
