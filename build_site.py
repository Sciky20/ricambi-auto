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
# CONFIGURAZIONE PORTALE (ricambiautocheck.it v4.6 Team Edition)
# ==========================================
NOME_PORTALE = "RicambiAuto Check"
DOMINIO_SITO = "https" + "://ricambiautocheck.it"
INDEXNOW_ENDPOINT = "https" + "://api.indexnow.org/indexnow"
INDEXNOW_FALLBACK_ENDPOINT = "https" + "://yandex.com/indexnow"

# ==========================================
# CONFIGURAZIONE AFFILIATI CENTRALIZZATA (affiliates_config.json)
# ==========================================
def load_affiliates_config():
    cfg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "affiliates_config.json")
    with open(cfg_path, "r", encoding="utf-8") as fh:
        return json.load(fh)

AFF_CFG = load_affiliates_config()
AMAZON_ENABLED = bool(AFF_CFG.get("amazon", {}).get("attivo", True))
AMAZON_TAG = AFF_CFG.get("amazon", {}).get("tag", "")
EBAY_ENABLED = bool(AFF_CFG.get("ebay", {}).get("attivo", True))
EBAY_CAMPID = AFF_CFG.get("ebay", {}).get("campid", "")
AWIN_ENABLED = bool(AFF_CFG.get("awin", {}).get("attivo", True))
AWIN_PUBLISHER_ID = AFF_CFG.get("awin", {}).get("publisher_id", "") if AWIN_ENABLED else ""
AWIN_MERCHANTS = AFF_CFG.get("awin", {}).get("merchants", [])


def merchant_ready(m):
    """Un merchant e' utilizzabile solo con flag attivo e MID compilato."""
    return bool(AWIN_PUBLISHER_ID and m.get("attivo") and str(m.get("mid", "")).strip() and (m.get("search_url") or m.get("url")))


def awin_active_merchants(categorie=None):
    return [m for m in AWIN_MERCHANTS if merchant_ready(m) and (categorie is None or m.get("categoria") in categorie)]


def awin_legacy_pick(categoria):
    """(mid, nome, url_template) del primo merchant attivo della categoria; nome di default se nessuno attivo."""
    pool = [m for m in AWIN_MERCHANTS if m.get("categoria") == categoria]
    ready = [m for m in pool if merchant_ready(m)]
    if ready:
        m = ready[0]
        return str(m["mid"]).strip(), m.get("nome", ""), m.get("search_url") or m.get("url", "")
    if pool:
        return "", pool[0].get("nome", ""), pool[0].get("search_url") or pool[0].get("url", "")
    return "", "", ""


AWIN_PARTS_MID, AWIN_PARTS_NAME, AWIN_PARTS_SEARCH = awin_legacy_pick("ricambi")
AWIN_TIRES_MID, AWIN_TIRES_NAME, AWIN_TIRES_SEARCH = awin_legacy_pick("pneumatici")
AWIN_VIN_MID, AWIN_VIN_NAME, AWIN_VIN_URL = awin_legacy_pick("storico")

INDEXNOW_KEY = os.environ.get("INDEXNOW_KEY") or "8f4e2a9c1b7d40369e5a1c8b2d7f4e90"
CONTACT_EMAIL = "redazione@ricambiautocheck.it"
MAX_AI_CALLS_PER_RUN = 18
MAX_AI_SECONDS = 85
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
:root {
  --bg: #f8fafc;
  --surface: #ffffff;
  --surface-alt: #f1f5f9;
  --carbon: #0b0f19;
  --carbon-soft: #161e2e;
  --border: #e2e8f0;
  --border-strong: #cbd5e1;
  --text: #0f172a;
  --muted: #475569;
  --orange: #f97316;
  --orange-dark: #ea580c;
  --cobalt: #2563eb;
  --cobalt-dark: #1d4ed8;
  --emerald: #16a34a;
  --emerald-dark: #15803d;
  --crimson: #dc2626;
}
*, *::before, *::after { box-sizing: border-box; }
html { line-height: 1.55; -webkit-text-size-adjust: 100%; scroll-behavior: smooth; }
body { margin: 0; font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: var(--bg); color: var(--text); -webkit-font-smoothing: antialiased; }
a { color: inherit; text-decoration: none; }
svg { display: inline-block; vertical-align: middle; flex-shrink: 0; }
table { border-collapse: collapse; width: 100%; }
button, input, select { font-family: inherit; }
button { cursor: pointer; border: none; }
h1, h2, h3, p, ul { margin: 0; }
ul { padding: 0; list-style: none; }
input:focus, select:focus { outline: none; border-color: var(--orange); box-shadow: 0 0 0 3px rgba(249, 115, 22, 0.22); }

.font-display { font-family: 'Space Grotesk', 'Inter', sans-serif; letter-spacing: -0.025em; }
.font-mono { font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace; }
.shell { max-width: 74rem; margin: 0 auto; padding: 0 1rem; }
.shell-narrow { max-width: 64rem; margin: 0 auto; padding: 0 1rem; }

/* TOPBAR & SEASONAL STRIP */
.season-bar { background: #1e293b; color: #e2e8f0; font-size: 11px; font-weight: 600; text-align: center; padding: 0.35rem 0.75rem; border-bottom: 1px solid #334155; }
.season-bar strong { color: #fdba74; }
.nav-bar { position: sticky; top: 0; z-index: 50; background: var(--carbon); color: #f8fafc; border-bottom: 1px solid #1e293b; }
.nav-in { max-width: 74rem; margin: 0 auto; padding: 0 1rem; height: 4.15rem; display: flex; justify-content: space-between; align-items: center; gap: 0.75rem; }
.logo-link { display: flex; align-items: center; gap: 0.65rem; }
.logo-icon { width: 2.3rem; height: 2.3rem; border-radius: 0.5rem; background: linear-gradient(135deg, var(--orange), var(--orange-dark)); color: #fff; display: flex; align-items: center; justify-content: center; box-shadow: 0 2px 10px rgba(249, 115, 22, 0.35); }
.nav-menu { display: flex; align-items: center; gap: 0.35rem; }
.nav-item { display: none; font-size: 0.8rem; font-weight: 600; color: #cbd5e1; padding: 0.4rem 0.65rem; border-radius: 0.375rem; transition: all 0.15s; }
.nav-item:hover { background: var(--carbon-soft); color: #fff; }
.nav-date { display: none; font-size: 11px; font-family: 'JetBrains Mono', monospace; background: var(--carbon-soft); border: 1px solid #334155; padding: 0.25rem 0.6rem; border-radius: 999px; color: #94a3b8; }
.nav-cta { font-size: 0.75rem; font-weight: 700; background: #fff; color: var(--carbon); padding: 0.48rem 0.85rem; border-radius: 0.375rem; }
.nav-cta:hover { background: #f1f5f9; }

/* HERO COCKPIT & CONFIGURATORE */
.cockpit-hero { background: radial-gradient(circle at 85% 20%, #1e293b 0%, var(--carbon) 62%); color: #fff; padding: 2.35rem 0 2.25rem; border-bottom: 3px solid var(--orange); }
.sub-hero { background: var(--surface); border-bottom: 1px solid var(--border); padding: 1.75rem 0; }
.config-box { background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.16); border-radius: 0.875rem; padding: 1.15rem; margin-top: 1.35rem; }
.config-grid { display: grid; grid-template-columns: 1fr; gap: 0.65rem; }
.cfg-select { width: 100%; padding: 0.85rem 0.95rem; border-radius: 0.5rem; background: #fff; border: 2px solid transparent; color: var(--text); font-size: 0.9rem; font-weight: 700; }
.search-field { width: 100%; padding: 0.82rem 1rem; border-radius: 0.5rem; background: rgba(15, 23, 42, 0.75); border: 1px solid #334155; color: #f8fafc; font-size: 0.88rem; font-weight: 500; }
.search-field::placeholder { color: #94a3b8; }

/* SUB-NAVIGATION TABS FOR VEHICLE */
.v-tabs { display: flex; gap: 0.45rem; overflow-x: auto; white-space: nowrap; margin-top: 1.15rem; padding-top: 0.95rem; border-top: 1px solid var(--border); }
.v-tab { font-size: 0.76rem; font-weight: 700; padding: 0.42rem 0.85rem; border-radius: 0.45rem; border: 1px solid var(--border-strong); background: var(--surface-alt); color: var(--muted); transition: all 0.15s; }
.v-tab:hover { border-color: var(--cobalt); color: var(--cobalt); background: #fff; }
.v-tab-active { background: var(--carbon) !important; color: #fff !important; border-color: var(--carbon) !important; }

/* SURFACES & PANELS */
.panel { background: var(--surface); border: 1px solid var(--border); border-radius: 0.875rem; box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05); }
.panel-accent { border-top: 4px solid var(--cobalt); overflow: hidden; }
.panel-danger { border-top: 4px solid var(--crimson); overflow: hidden; }
.panel-hdr { padding: 1.5rem; background: var(--surface); border-bottom: 1px solid var(--border); }
.panel-cnt { padding: 1.5rem; }
.tile-soft { background: var(--surface-alt); border: 1px solid var(--border); border-radius: 0.625rem; padding: 1rem; }
.tile-green { background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 0.625rem; padding: 1rem; }
.tile-alert { background: #fef2f2; border: 1px solid #fecaca; border-left: 5px solid var(--crimson); border-radius: 0.625rem; padding: 1rem 1.15rem; }
.tile-warn { background: #fffbeb; border: 1px solid #fde68a; border-radius: 0.625rem; padding: 1rem; }
.cad-box { background: var(--carbon); border: 1px solid #1e293b; border-radius: 0.75rem; padding: 1.1rem; color: #fff; margin-bottom: 1.5rem; }
.verify-banner { background: linear-gradient(135deg, #f0fdf4 0%, #ecfdf5 100%); border: 1px solid #86efac; border-left: 5px solid var(--emerald); border-radius: 0.75rem; padding: 1.1rem 1.25rem; margin-bottom: 1.25rem; }
.vin-card { background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%); color: #f8fafc; border: 1px solid #334155; border-left: 4px solid #38bdf8; border-radius: 0.75rem; padding: 1.1rem; }

/* TAGS & CHIPS */
.tag { display: inline-flex; align-items: center; gap: 0.35rem; font-size: 11px; font-weight: 700; padding: 0.25rem 0.65rem; border-radius: 999px; border: 1px solid var(--border); background: var(--surface-alt); color: var(--text); }
.tag-green { background: #dcfce7; border-color: #86efac; color: #166534; font-family: 'JetBrains Mono', monospace; }
.tag-red { background: var(--crimson); border-color: var(--crimson); color: #fff; font-family: 'JetBrains Mono', monospace; text-transform: uppercase; }
.tag-red-light { background: #fee2e2; border-color: #fca5a5; color: #991b1b; }
.tag-orange { background: rgba(249, 115, 22, 0.16); border-color: rgba(249, 115, 22, 0.45); color: #fdba74; font-family: 'JetBrains Mono', monospace; text-transform: uppercase; }
.tag-cobalt { background: #dbeafe; border-color: #93c5fd; color: #1e40af; font-family: 'JetBrains Mono', monospace; }

/* GRIDS */
.cols-2 { display: grid; grid-template-columns: 1fr; gap: 0.85rem; }
.cols-3 { display: grid; grid-template-columns: 1fr; gap: 1rem; }
.cols-4 { display: grid; grid-template-columns: 1fr; gap: 0.85rem; }
.dash-grid { display: grid; grid-template-columns: 1fr; gap: 1.5rem; }

/* BUTTONS */
.cta-amz { display: flex; align-items: center; justify-content: center; gap: 0.5rem; background: #f59e0b; color: #0f172a; font-weight: 800; font-size: 0.875rem; padding: 0.85rem 1.1rem; border-radius: 0.5rem; transition: all 0.15s; box-shadow: 0 2px 6px rgba(245, 158, 11, 0.25); }
.cta-amz:hover { background: #d97706; transform: translateY(-1px); }
.cta-eby { display: flex; align-items: center; justify-content: center; gap: 0.5rem; background: var(--cobalt); color: #fff; font-weight: 800; font-size: 0.875rem; padding: 0.85rem 1.1rem; border-radius: 0.5rem; transition: all 0.15s; }
.cta-eby:hover { background: var(--cobalt-dark); transform: translateY(-1px); }
.cta-awin { display: flex; align-items: center; justify-content: center; gap: 0.5rem; background: var(--emerald); color: #fff; font-weight: 800; font-size: 0.875rem; padding: 0.85rem 1.1rem; border-radius: 0.5rem; transition: all 0.15s; box-shadow: 0 2px 6px rgba(22, 163, 74, 0.22); }
.cta-awin:hover { background: var(--emerald-dark); transform: translateY(-1px); }
.cta-orange { display: flex; align-items: center; justify-content: center; gap: 0.5rem; background: var(--orange); color: #fff; font-weight: 800; font-size: 0.875rem; padding: 0.85rem 1.1rem; border-radius: 0.5rem; transition: all 0.15s; }
.cta-orange:hover { background: var(--orange-dark); }
.cta-carbon { display: flex; align-items: center; justify-content: center; gap: 0.5rem; background: var(--carbon); color: #fff; font-weight: 800; font-size: 0.875rem; padding: 0.85rem 1.1rem; border-radius: 0.5rem; transition: all 0.15s; }
.cta-carbon:hover { background: #1e293b; }
.pill-btn { font-size: 11px; font-weight: 700; background: #fff; color: var(--text); border: 1px solid var(--border-strong); padding: 0.35rem 0.7rem; border-radius: 0.375rem; transition: all 0.15s; }
.pill-btn:hover { background: var(--surface-alt); border-color: var(--text); }
.pill-active { background: var(--carbon) !important; color: #fff !important; border-color: var(--carbon) !important; }
.pill-dark { font-size: 11px; font-weight: 600; background: rgba(255,255,255,0.08); color: #e2e8f0; border: 1px solid rgba(255,255,255,0.16); padding: 0.3rem 0.65rem; border-radius: 0.375rem; transition: all 0.15s; }
.pill-dark:hover { background: var(--orange); border-color: var(--orange); color: #fff; }

/* TABLES */
.data-box { border: 1px solid var(--border); border-radius: 0.75rem; overflow: hidden; background: #fff; margin-bottom: 1.5rem; }
.data-hdr { background: var(--surface-alt); padding: 0.8rem 1.1rem; border-bottom: 1px solid var(--border); display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; }
.data-tbl th { background: var(--surface-alt); padding: 0.7rem 1rem; font-size: 0.75rem; font-weight: 700; color: var(--muted); text-align: left; border-bottom: 1px solid var(--border); }
.data-tbl td { padding: 0.75rem 1rem; font-size: 0.825rem; border-top: 1px solid var(--border); vertical-align: middle; }
.data-tbl tr:hover td { background: #f8fafc; }

/* VEHICLE CARDS & QUICK TILES */
.cat-tile { display: flex; align-items: center; gap: 0.85rem; background: #fff; border: 1px solid var(--border); border-radius: 0.75rem; padding: 1rem; transition: all 0.15s; }
.cat-tile:hover { border-color: var(--orange); transform: translateY(-2px); box-shadow: 0 8px 20px rgba(15, 23, 42, 0.06); }
.cat-ico { width: 2.65rem; height: 2.65rem; border-radius: 0.625rem; background: #fff7ed; color: var(--orange-dark); display: flex; align-items: center; justify-content: center; flex-shrink: 0; border: 1px solid #fed7aa; }

.v-card { display: flex; flex-direction: column; justify-content: space-between; background: #fff; padding: 1.2rem; border-radius: 0.75rem; border: 1px solid var(--border); border-left: 4px solid var(--cobalt); transition: all 0.15s; }
.v-card:hover { border-color: var(--cobalt); box-shadow: 0 10px 22px rgba(37, 99, 235, 0.08); transform: translateY(-2px); }
.v-card[data-cat="moto-e-scooter"] { border-left-color: var(--orange); }
.v-card[data-cat="suv-e-crossover"] { border-left-color: var(--emerald); }
.v-card[data-cat="auto-ibride"] { border-left-color: #0891b2; }

.mob-dock { position: fixed; bottom: 0; left: 0; right: 0; z-index: 40; background: var(--carbon); border-top: 2px solid var(--orange); padding: 0.6rem 0.75rem; box-shadow: 0 -4px 16px rgba(0, 0, 0, 0.25); }
.cookie-bar { position: fixed; bottom: 4.1rem; left: 0.75rem; right: 0.75rem; z-index: 45; max-width: 54rem; margin: 0 auto; background: #0f172a; color: #e2e8f0; border: 1px solid #334155; border-left: 4px solid var(--orange); border-radius: 0.65rem; padding: 0.75rem 1rem; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0.75rem; font-size: 0.76rem; box-shadow: 0 10px 25px rgba(0, 0, 0, 0.35); }
.site-footer { background: var(--carbon); color: #94a3b8; border-top: 3px solid var(--orange); margin-top: 4rem; padding: 2.75rem 0 4.75rem; }
.site-footer a:hover { color: #fff; }
.hidden { display: none !important; }
.bg-verify-active { background: #16a34a !important; color: #fff !important; border-color: #16a34a !important; }
.box-checked { background: #dcfce7 !important; border-color: #16a34a !important; }

/* MOBILE CARD STACKING FOR WIDE TABLES */
@media (max-width: 639px) {
  .mob-stack thead { display: none; }
  .mob-stack, .mob-stack tbody, .mob-stack tr, .mob-stack td { display: block; width: 100%; }
  .mob-stack tr { padding: 0.85rem 1rem; border-top: 1px solid var(--border); }
  .mob-stack td { border: none; padding: 0.25rem 0; text-align: left !important; }
  .mob-stack td[data-lbl]::before { content: attr(data-lbl) ": "; font-size: 11px; font-weight: 700; color: var(--muted); text-transform: uppercase; }
}

@media (min-width: 640px) {
  .shell, .shell-narrow { padding: 0 1.5rem; }
  .nav-item { display: inline-block; }
  .panel-hdr, .panel-cnt { padding: 1.75rem; }
  .config-grid { grid-template-columns: 1fr 1.35fr auto; }
  .cols-2 { grid-template-columns: repeat(2, 1fr); }
  .cols-3 { grid-template-columns: repeat(3, 1fr); }
  .cols-4 { grid-template-columns: repeat(2, 1fr); }
  .mob-dock { display: none; }
  .cookie-bar { bottom: 1rem; }
  .site-footer { padding-bottom: 2.75rem; }
}
@media (min-width: 960px) {
  .nav-date { display: inline-flex; }
  .cols-4 { grid-template-columns: repeat(4, 1fr); }
  .dash-grid { grid-template-columns: 1.65fr 1fr; align-items: start; }
  .sticky-side { position: sticky; top: 5.15rem; }
}
@media print {
  .season-bar, .nav-bar, .v-tabs, .mob-dock, .cookie-bar, .site-footer, .no-print { display: none !important; }
  body { background: #fff; }
  .dash-grid { display: block; }
  .panel, .data-box, .verify-banner { box-shadow: none; break-inside: avoid; }
}
"""

STORE_CSS = r"""
/* TABELLA MULTI-STORE + KIT MANUTENZIONE */
.store-box { background: var(--surface); border: 2px solid var(--border-strong); border-radius: 0.75rem; margin-bottom: 1.35rem; overflow: hidden; }
.store-hdr { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 0.5rem; padding: 0.85rem 1.1rem; background: var(--surface-alt); border-bottom: 1px solid var(--border); }
.store-tbl { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
.store-tbl th { text-align: left; font-size: 11px; text-transform: uppercase; color: var(--muted); padding: 0.6rem 1.1rem; }
.store-tbl td { padding: 0.75rem 1.1rem; border-top: 1px solid var(--border); vertical-align: middle; }
.store-badge { display: inline-block; font-size: 11px; font-weight: 800; padding: 2px 8px; border-radius: 999px; background: #dcfce7; color: #166534; border: 1px solid #86efac; }
.store-btn { white-space: nowrap; min-width: 11rem; padding: 0.7rem 1rem; font-size: 0.85rem; }
.kit-box { border: 2px solid #f59e0b; background: linear-gradient(135deg, #fffbeb 0%, #ffffff 70%); border-radius: 0.75rem; padding: 1.35rem; margin-bottom: 1.35rem; box-shadow: 0 4px 14px rgba(245, 158, 11, 0.14); }
.kit-list { display: grid; grid-template-columns: 1fr; gap: 0.5rem; margin: 0.85rem 0 1.1rem; padding: 0; list-style: none; }
.kit-list li { background: #fff; border: 1px solid var(--border); border-radius: 0.5rem; padding: 0.55rem 0.8rem; font-size: 0.82rem; font-weight: 600; }
.kit-list li a { color: inherit; }
@media (min-width: 640px) { .kit-list { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 639px) {
  .store-tbl thead { display: none; }
  .store-tbl, .store-tbl tbody, .store-tbl tr, .store-tbl td { display: block; width: 100%; }
  .store-tbl tr { padding: 0.85rem 1rem; border-top: 1px solid var(--border); }
  .store-tbl td { border: none; padding: 0.25rem 0; }
  .store-btn { width: 100%; }
}
"""
CORE_CSS += STORE_CSS

EXTRA_CSS = r"""
/* UX MODERNA: ricerca istantanea, griglia marche, tabelle mobile senza scroll orizzontale */
body { font-size: 16px; line-height: 1.6; }
input, select, textarea { font-size: 16px; }
img, svg { max-width: 100%; height: auto; }
.panel, .v-card, .data-box, .store-box, .cat-tile { box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06), 0 1px 2px rgba(15, 23, 42, 0.04); }
.panel, .v-card, .data-box, .store-box, .kit-box { border-radius: 1rem; }
.data-tbl th, .data-tbl td, .store-tbl td, .store-tbl th { overflow-wrap: anywhere; }
.kit-box { border-width: 2px; position: relative; }
.kit-box::before { content: "KIT MANUTENZIONE"; position: absolute; top: -0.65rem; left: 1rem; background: #f59e0b; color: #0f172a; font-size: 10px; font-weight: 800; letter-spacing: 0.06em; padding: 2px 9px; border-radius: 999px; }
.store-badge { white-space: nowrap; }
.sg-box { margin-top: 0.5rem; background: #fff; border: 1px solid var(--border); border-radius: 0.75rem; box-shadow: 0 10px 28px rgba(15, 23, 42, 0.22); overflow: hidden; color: var(--text); }
.sg-item { display: flex; justify-content: space-between; align-items: center; gap: 0.75rem; padding: 0.7rem 0.95rem; border-top: 1px solid var(--border); font-size: 0.86rem; }
.sg-item:first-child { border-top: none; }
.sg-item:hover, .sg-item:focus { background: var(--surface-alt); }
.sg-oem { font-family: 'JetBrains Mono', ui-monospace, monospace; font-size: 0.72rem; color: var(--muted); text-align: right; }
.sg-empty { padding: 0.8rem 0.95rem; font-size: 0.84rem; color: var(--muted); }
.brand-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.6rem; }
.brand-chip { display: flex; justify-content: space-between; align-items: center; gap: 0.4rem; background: #fff; border: 1px solid var(--border); border-radius: 0.75rem; padding: 0.75rem 0.9rem; font-weight: 700; font-size: 0.86rem; box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05); transition: all 0.15s; }
.brand-chip:hover { border-color: var(--text); transform: translateY(-1px); box-shadow: 0 6px 16px rgba(15, 23, 42, 0.09); }
.brand-chip span { font-size: 11px; color: var(--muted); font-weight: 600; }
@media (min-width: 640px) { .brand-grid { grid-template-columns: repeat(3, 1fr); } }
@media (min-width: 960px) { .brand-grid { grid-template-columns: repeat(4, 1fr); } }
@media (max-width: 639px) {
  h1.font-display { font-size: 1.6rem !important; }
  .data-tbl:not(.mob-stack) tr:has(> th + td) { display: block; padding: 0.7rem 1rem; border-top: 1px solid var(--border); }
  .data-tbl:not(.mob-stack) tr:has(> th + td) > th, .data-tbl:not(.mob-stack) tr:has(> th + td) > td { display: block; width: 100% !important; border: none; padding: 0.15rem 0; background: transparent; }
  .data-hdr { flex-wrap: wrap; }
  main.shell, .shell { overflow-x: clip; }
}
"""
CORE_CSS += EXTRA_CSS

AFFILIATE_DISCLAIMER = "In qualità di Affiliato Amazon, ricevo un guadagno dagli acquisti idonei. Partecipo inoltre ai programmi eBay Partner Network e Awin (commissioni senza costi aggiuntivi per l'utente)."
MESI_IT = ["Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno", "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre"]

CRO_CSS = """
html { scroll-behavior: smooth; }
.aff-note { font-size: 0.72rem; color: var(--muted); line-height: 1.5; margin-top: 0.7rem; }
.cmp-bar { display: none; }
@media (max-width: 767px) {
  .cmp-bar { display: flex; align-items: center; gap: 0.5rem; position: fixed; left: 0; right: 0; bottom: 0; z-index: 45; padding: 0.6rem 0.75rem calc(0.6rem + env(safe-area-inset-bottom)); background: #0f172a; border-top: 3px solid #facc15; box-shadow: 0 -4px 16px rgba(0, 0, 0, 0.3); }
  .cmp-bar.closed { display: none; }
  .cmp-go { flex: 1; text-align: center; background: #facc15; color: #0f172a !important; font-weight: 800; font-size: 0.98rem; padding: 0.8rem 0.75rem; border-radius: 10px; text-decoration: none; }
  .cmp-x { flex: none; width: 2.75rem; height: 2.75rem; border: 1px solid #475569; border-radius: 10px; background: transparent; color: #f8fafc; font-size: 1.5rem; line-height: 1; cursor: pointer; }
  body.has-cmp { padding-bottom: 4.6rem; }
}
@media print { .cmp-bar { display: none !important; } }
"""
CORE_CSS += CRO_CSS


def verified_label():
    d = datetime.now()
    return f"{MESI_IT[d.month - 1]} {d.year}"


def clean_query(text):
    """Query store pulita: niente parentesi (e relativo contenuto) né caratteri speciali; '/' solo nelle misure gomme (205/55)."""
    s = re.sub(r"\([^)]*\)", " ", str(text))
    s = re.sub(r"(?<!\d)/|/(?!\d)", " ", s)
    s = re.sub(r"[^\w\s/.+-]", " ", s)
    return re.sub(r"\s{2,}", " ", s).strip()


def qp(query):
    return urllib.parse.quote_plus(clean_query(query))


def clean_aff_url(u):
    """Restituisce solo URL https:// puliti (niente parentesi Markdown, spazi o schemi diversi)."""
    if not u or not u.startswith("https://"):
        return ""
    if any(ch in u for ch in "[]() \n\t\"'<>"):
        return ""
    return u


def amazon_search_url(query):
    return "https" + f"://www.amazon.it/s?k={qp(query)}&tag={AMAZON_TAG}"


def ebay_search_url(query, customid):
    return ("https" + f"://www.ebay.it/sch/i.html?_nkw={qp(query)}"
            f"&mkcid=1&mkrid=724-53478-19255-0&siteid=101&campid={EBAY_CAMPID}&customid={customid}&toolid=10001&mkevt=1")


def awin_merchant_link(m, query, clickref):
    if m.get("search_url"):
        return clean_aff_url(build_awin_search(str(m["mid"]).strip(), m["search_url"], query, clickref))
    return clean_aff_url(build_awin_deeplink(str(m["mid"]).strip(), m["url"], clickref))


def _aff_btn(url, css, label):
    return f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="nofollow sponsored noopener" class="{css} store-btn">{label} &rarr;</a>'


def get_store_table(item_id, title, amz_url, eby_url, queries_by_cat, suffix=""):
    """Tabella 'Dove acquistare al miglior prezzo': Amazon, eBay + merchant Awin con attivo=true e MID compilato."""
    rows = []
    amz_url, eby_url = clean_aff_url(amz_url), clean_aff_url(eby_url)
    if AMAZON_ENABLED and amz_url:
        rows.append(("Amazon.it", '<span class="store-badge">Consegna rapida Prime</span>', _aff_btn(amz_url, "cta-amz", "Vedi su Amazon")))
    if EBAY_ENABLED and eby_url:
        rows.append(("eBay.it", '<span class="store-badge" style="background:#dbeafe;color:#1e40af;border-color:#93c5fd">Miglior prezzo e compatibili</span>', _aff_btn(eby_url, "cta-eby", "Vedi su eBay")))
    tag_s = f"-{suffix}" if suffix else ""
    for m in awin_active_merchants(list(queries_by_cat.keys())):
        q = queries_by_cat[m["categoria"]]
        link = awin_merchant_link(m, q, f"{item_id}-tbl-{m['id']}{tag_s}")
        if link:
            badge = html.escape(m.get("badge") or "Negozio partner")
            rows.append((html.escape(m.get("nome", m["id"])), f'<span class="store-badge" style="background:#ecfdf5">{badge}</span>', _aff_btn(link, "cta-awin", f"Vedi su {html.escape(m.get('nome', m['id']))}")))
    if not rows:
        return ""
    body = "".join(f'<tr><td data-lbl="Negozio" style="font-weight:800">{n}</td><td data-lbl="Vantaggio">{b}</td><td style="text-align:right">{btn}</td></tr>' for n, b, btn in rows)
    return f'''<div id="tabella-store" class="store-box"><div class="store-hdr"><strong class="font-display" style="font-size:1rem">Dove acquistare al miglior prezzo</strong><span style="font-size:0.78rem;color:var(--muted)">{html.escape(title)}</span></div>
    <table class="store-tbl"><thead><tr><th>Negozio</th><th>Vantaggio</th><th></th></tr></thead><tbody>{body}</tbody></table><p class="aff-note">{AFFILIATE_DISCLAIMER}</p></div>'''


def get_kit_box(item_id, v_name, kit_query, components, suffix=""):
    """Box 'Kit Manutenzione Completa Consigliato' con pulsanti Amazon / eBay per il kit completo."""
    tag_s = f"-{suffix}" if suffix else ""
    amz = clean_aff_url(amazon_search_url(kit_query)) if AMAZON_ENABLED else ""
    eby = clean_aff_url(ebay_search_url(kit_query, f"{item_id}-kitfull{tag_s}")) if EBAY_ENABLED else ""
    if not (amz or eby):
        return ""
    chips = "".join(
        f'<li><a href="{html.escape(clean_aff_url(amazon_search_url(q)), quote=True)}" target="_blank" rel="nofollow sponsored noopener">&#10003; {html.escape(lbl)}</a></li>'
        for lbl, q in components if clean_aff_url(amazon_search_url(q))
    )
    btns = (_aff_btn(amz, "cta-amz", "Acquista il kit completo su Amazon") if amz else "") + (_aff_btn(eby, "cta-eby", "Acquista il kit completo su eBay") if eby else "")
    return f'''<div class="kit-box no-print"><span class="tag tag-green">RISPARMIA ACQUISTANDO TUTTO INSIEME</span>
    <h2 class="font-display" style="font-size:1.2rem;font-weight:800;margin-top:0.5rem">Kit Manutenzione Completa Consigliato per {html.escape(v_name)}</h2>
    <p style="font-size:0.84rem;color:var(--muted);margin-top:0.3rem">I ricambi che si sostituiscono più spesso su questo modello, da acquistare in un unico ordine:</p>
    <ul class="kit-list">{chips}</ul>
    <div class="cols-2">{btns}</div></div>'''


def get_model_kit_box(item, suffix=""):
    v_name = format_vehicle_name(item)
    if is_moto_or_scooter(item):
        comps = [("Olio motore 4T 10W40", f"olio motore 4t 10w40 {v_name}"), ("Filtro olio", f"filtro olio {v_name}"), ("Filtro aria", f"filtro aria {v_name}"), ("Candela di accensione", f"candela accensione {v_name}")]
        kit_q = f"kit tagliando olio filtro aria candela {v_name}"
    else:
        tergi = item["spazzole_tergicristallo"].split("(")[0].strip()
        comps = [("Filtro olio", f"filtro olio {v_name}"), ("Filtro aria motore", f"filtro aria {v_name}"), ("Filtro abitacolo", f"filtro abitacolo {v_name}"), (f"Spazzole tergicristallo ({tergi})", f"spazzole tergicristallo bosch aerotwin {v_name}")]
        kit_q = f"kit tagliando filtri olio aria abitacolo spazzole tergicristallo {v_name}"
    return get_kit_box(item["id"], v_name, kit_q, comps, suffix)


def get_model_store_table(item, amz_url, eby_url, suffix=""):
    v_name = format_vehicle_name(item)
    din_s = extract_din_short(item["codice_batteria_din"])
    first_tire = item["misure_pneumatici"].split(",")[0].strip()
    qs = {"ricambi": f"batteria {v_name} {din_s}"}
    if not is_moto_or_scooter(item):
        qs["pneumatici"] = first_tire
    return get_store_table(item["id"], f"Batteria {din_s} per {v_name}", amz_url, eby_url, qs, suffix)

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
function goCompare(e) {
    var t = document.getElementById('tabella-store');
    if (!t) return true;
    if (e && e.preventDefault) e.preventDefault();
    t.scrollIntoView({behavior: 'smooth', block: 'start'});
    return false;
}
function closeCmpBar() {
    var b = document.getElementById('cmpBar');
    if (b) b.classList.add('closed');
    document.body.classList.remove('has-cmp');
}
function dismissCookieBar() {
    var bar = document.getElementById('gdprBanner');
    if (bar) bar.classList.add('hidden');
    try { localStorage.setItem('rac_gdpr_ok', '1'); } catch (e) {}
}
(function() {
    try {
        if (localStorage.getItem('rac_gdpr_ok') === '1') {
            var bar = document.getElementById('gdprBanner');
            if (bar) bar.classList.add('hidden');
        }
    } catch (e) {}
})();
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


def build_awin_deeplink(mid, dest_url, clickref):
    if not (AWIN_PUBLISHER_ID and mid and dest_url):
        return ""
    encoded_dest = urllib.parse.quote(dest_url, safe="")
    clean_ref = urllib.parse.quote(str(clickref)[:45], safe="")
    awin_host = "https" + "://www.awin1.com/cread.php"
    return (
        f"{awin_host}?awinmid={mid}"
        f"&awinaffid={AWIN_PUBLISHER_ID}&clickref={clean_ref}&ued={encoded_dest}"
    )


def build_awin_search(mid, search_template, query_str, clickref):
    if not (mid and search_template):
        return ""
    dest = search_template.format(query=qp(query_str))
    return build_awin_deeplink(mid, dest, clickref)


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


def get_vehicle_nav_tabs(item, active_tab="scheda"):
    vid = item["id"]
    if is_moto_or_scooter(item):
        tabs = [
            ("scheda", f"/modello/{vid}/", "Scheda & Batteria"),
            ("guida", f"/guida/sostituzione-{vid}/", "Guida Montaggio"),
            ("diagnosi", f"/diagnosi/errori-{vid}/", "Diagnosi & Sintomi"),
        ]
    else:
        tabs = [
            ("scheda", f"/modello/{vid}/", "Scheda Completa & Batteria"),
            ("tergi", f"/tergicristalli/{vid}/", "Spazzole Tergicristallo"),
            ("catene", f"/catene-neve/{vid}/", "Catene & Calze Neve"),
            ("guida", f"/guida/sostituzione-{vid}/", "Guida Montaggio"),
            ("diagnosi", f"/diagnosi/errori-{vid}/", "Diagnosi"),
        ]
    links = "".join([
        f'<a href="{url}" class="v-tab {"v-tab-active" if key == active_tab else ""}">{label}</a>'
        for key, url, label in tabs
    ])
    return f'<div class="v-tabs">{links}</div>'


def get_ten_second_verify_box(item):
    v_name = format_vehicle_name(item)
    din_s = extract_din_short(item["codice_batteria_din"])
    dim_s = item["dimensioni_batteria_mm"]
    polo_txt = "Polo positivo a Sinistra (SX)" if "sx" in dim_s.lower() else "Polo positivo a Destra (DX)"
    moto = is_moto_or_scooter(item)

    if moto:
        checks = [
            ("1. Sigla & Tecnologia", f"{din_s} (AGM sigillata)"),
            ("2. Ingombro Vano", f"{dim_s} — {polo_txt}"),
            ("3. Codice OEM", clean_search_term(item["codice_oem"])),
            ("4. Spunto & Mantenimento", "Verificare Ah/CCA pari o superiori")
        ]
    else:
        checks = [
            ("1. Sigla & Tecnologia", item["codice_batteria_din"]),
            ("2. Misure & Polo", f"{dim_s} ({polo_txt})"),
            ("3. Spazzole Tergi", item["spazzole_tergicristallo"]),
            ("4. Gomme a Libretto", item["misure_pneumatici"])
        ]

    cells = "".join([
        f'<div style="background:#fff;border:1px solid #bbf7d0;border-radius:0.5rem;padding:0.55rem 0.75rem"><span style="font-size:10px;font-weight:800;text-transform:uppercase;color:#166534;display:block">{html.escape(k)}</span><strong class="font-mono" style="font-size:0.77rem;color:var(--text)">{html.escape(v)}</strong></div>'
        for k, v in checks
    ])
    return f"""<div class="verify-banner">
        <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.4rem;margin-bottom:0.65rem">
            <strong style="font-size:0.82rem;color:#14532d;text-transform:uppercase;letter-spacing:0.03em">Verifica Compatibilità in 10 Secondi &mdash; {html.escape(v_name)}</strong>
            <span class="tag tag-green" style="font-size:10px">4 CONTROLLI ANTI-ERRORE</span>
        </div>
        <div class="cols-2" style="gap:0.55rem">{cells}</div>
    </div>"""


def get_vehicle_blueprint_svg(item):
    din_esc = html.escape(extract_din_short(item["codice_batteria_din"]))
    dim_esc = html.escape(item["dimensioni_batteria_mm"])
    oem_esc = html.escape(clean_search_term(item["codice_oem"]))
    moto = is_moto_or_scooter(item)
    is_sx = "sx" in item["dimensioni_batteria_mm"].lower()

    if is_sx:
        left_term = '<rect x="72" y="92" width="26" height="14" rx="2" fill="#dc2626" stroke="#fca5a5" stroke-width="1.4"/><text x="85" y="102" text-anchor="middle" fill="#fff" font-family="monospace" font-size="10" font-weight="bold">+</text>'
        right_term = '<rect x="172" y="92" width="26" height="14" rx="2" fill="#1e293b" stroke="#94a3b8" stroke-width="1.4"/><text x="185" y="102" text-anchor="middle" fill="#cbd5e1" font-family="monospace" font-size="10" font-weight="bold">-</text>'
        polo_lbl = "POLO POSITIVO A SINISTRA (SX)"
    else:
        left_term = '<rect x="72" y="92" width="26" height="14" rx="2" fill="#1e293b" stroke="#94a3b8" stroke-width="1.4"/><text x="85" y="102" text-anchor="middle" fill="#cbd5e1" font-family="monospace" font-size="10" font-weight="bold">-</text>'
        right_term = '<rect x="172" y="92" width="26" height="14" rx="2" fill="#dc2626" stroke="#fca5a5" stroke-width="1.4"/><text x="185" y="102" text-anchor="middle" fill="#fff" font-family="monospace" font-size="10" font-weight="bold">+</text>'
        polo_lbl = "POLO POSITIVO A DESTRA (DX)"

    if moto:
        body = f'<rect x="55" y="34" width="160" height="80" rx="6" fill="#161e2e" stroke="#f97316" stroke-width="1.8"/>{left_term}{right_term}<text x="135" y="62" text-anchor="middle" fill="#f8fafc" font-family="monospace" font-size="10.5" font-weight="bold">{din_esc}</text><text x="135" y="78" text-anchor="middle" fill="#fdba74" font-family="monospace" font-size="8.5">{polo_lbl}</text><text x="135" y="128" text-anchor="middle" fill="#94a3b8" font-family="monospace" font-size="8.5">LATO FRONTALE MORSETTI</text><rect x="235" y="38" width="165" height="72" rx="6" fill="#161e2e" stroke="#38bdf8" stroke-width="1.4"/><text x="317" y="64" text-anchor="middle" fill="#bae6fd" font-family="monospace" font-size="9" font-weight="bold">TECNOLOGIA AGM</text><text x="317" y="81" text-anchor="middle" fill="#e2e8f0" font-family="monospace" font-size="8.5">Sigillata senza</text><text x="317" y="94" text-anchor="middle" fill="#e2e8f0" font-family="monospace" font-size="8.5">manutenzione</text><text x="210" y="148" text-anchor="middle" fill="#cbd5e1" font-family="monospace" font-size="10">Vano Batteria: {dim_esc}</text>'
        sub = "VISTA DALL'ALTO — POLARITÀ BATTERIA MOTO / SCOOTER"
    else:
        tergi_esc = html.escape(item["spazzole_tergicristallo"].split("(")[0].strip())
        gomme_esc = html.escape(item["misure_pneumatici"].split(",")[0].strip())
        body = f'<rect x="55" y="34" width="160" height="80" rx="6" fill="#161e2e" stroke="#f97316" stroke-width="1.8"/>{left_term}{right_term}<text x="135" y="62" text-anchor="middle" fill="#f8fafc" font-family="monospace" font-size="10.5" font-weight="bold">{din_esc}</text><text x="135" y="78" text-anchor="middle" fill="#fdba74" font-family="monospace" font-size="8">{polo_lbl}</text><text x="135" y="128" text-anchor="middle" fill="#94a3b8" font-family="monospace" font-size="8.5">LATO MORSETTI (FRONTALE)</text><rect x="232" y="34" width="168" height="36" rx="5" fill="#161e2e" stroke="#38bdf8" stroke-width="1.5"/><text x="316" y="56" text-anchor="middle" fill="#bae6fd" font-family="monospace" font-size="8.5">Tergi: {tergi_esc}</text><rect x="232" y="78" width="168" height="36" rx="5" fill="#161e2e" stroke="#34d399" stroke-width="1.5"/><text x="316" y="100" text-anchor="middle" fill="#a7f3d0" font-family="monospace" font-size="8.5">Gomma: {gomme_esc}</text><text x="210" y="148" text-anchor="middle" fill="#cbd5e1" font-family="monospace" font-size="10">Quota Alloggiamento DIN: {dim_esc}</text>'
        sub = "VISTA DALL'ALTO — POLARITÀ MORSETTI & QUOTE RICAMBI"

    return f'<div class="cad-box"><div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:0.5rem;margin-bottom:0.65rem"><span class="font-mono" style="font-size:11px;font-weight:700;color:#fdba74">{sub}</span><span class="font-mono" style="font-size:11px;color:#94a3b8">OEM: {oem_esc}</span></div><svg viewBox="0 0 420 160" style="width:100%;max-height:185px" role="img" aria-label="Schema polarità batteria vista dall alto"><defs><pattern id="cadGrid" width="20" height="20" patternUnits="userSpaceOnUse"><path d="M 20 0 L 0 0 0 20" fill="none" stroke="#1e293b" stroke-width="0.9"/></pattern></defs><rect width="420" height="160" rx="6" fill="#0b0f19"/><rect width="420" height="160" rx="6" fill="url(#cadGrid)"/>{body}</svg></div>'


def get_wiper_connector_svg(tergi_str):
    t_low = str(tergi_str).lower()
    if "pinch" in t_low:
        conn_name = "PINCH TAB (Pulsante Laterale)"
        shape = '<rect x="115" y="42" width="190" height="26" rx="4" fill="#1e293b" stroke="#38bdf8" stroke-width="2"/><rect x="185" y="34" width="50" height="10" rx="2" fill="#f97316"/><circle cx="175" cy="55" r="5" fill="#38bdf8"/><circle cx="245" cy="55" r="5" fill="#38bdf8"/><text x="210" y="92" text-anchor="middle" fill="#e2e8f0" font-family="monospace" font-size="9.5">Premi le due alette laterali per sfilare la spazzola</text>'
    elif "top lock" in t_low:
        conn_name = "TOP LOCK (Pulsante Superiore Quadrato)"
        shape = '<rect x="115" y="44" width="190" height="24" rx="4" fill="#1e293b" stroke="#38bdf8" stroke-width="2"/><rect x="196" y="36" width="28" height="12" rx="2" fill="#f97316" stroke="#fff" stroke-width="1"/><text x="210" y="92" text-anchor="middle" fill="#e2e8f0" font-family="monospace" font-size="9.5">Premi il pulsantino quadrato superiore e tira in avanti</text>'
    elif "baionetta" in t_low or "bayonet" in t_low:
        conn_name = "BAIONETTA (Innesto Lineare con Perno)"
        shape = '<rect x="105" y="46" width="210" height="20" rx="3" fill="#1e293b" stroke="#38bdf8" stroke-width="2"/><circle cx="210" cy="56" r="6" fill="#f97316"/><line x1="160" y1="56" x2="260" y2="56" stroke="#38bdf8" stroke-width="1.5" stroke-dasharray="4 3"/><text x="210" y="92" text-anchor="middle" fill="#e2e8f0" font-family="monospace" font-size="9.5">Allinea il perno centrale e fai scorrere sul braccio piatto</text>'
    else:
        conn_name = "U-HOOK (Gancio Classico a U 9x3 / 9x4 mm)"
        shape = '<path d="M 130 44 H 245 A 13 13 0 0 1 245 70 H 165" fill="none" stroke="#38bdf8" stroke-width="4" stroke-linecap="round"/><rect x="182" y="48" width="44" height="18" rx="3" fill="#f97316"/><text x="210" y="94" text-anchor="middle" fill="#e2e8f0" font-family="monospace" font-size="9.5">Ruota la spazzola a 90° e sgancia l\'archetto a U</text>'

    return f'<div class="cad-box"><div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:0.5rem;margin-bottom:0.55rem"><span class="font-mono" style="font-size:11px;font-weight:700;color:#38bdf8">SCHEMA ATTACCO BRACCIO TERGICRISTALLO</span><span class="font-mono" style="font-size:11px;color:#fdba74">{conn_name}</span></div><svg viewBox="0 0 420 112" style="width:100%;max-height:135px" role="img" aria-label="Schema attacco spazzole tergicristallo"><rect width="420" height="112" rx="6" fill="#0b0f19"/>{shape}</svg></div>'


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
            time.sleep(3.8)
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
    raw_batt_top = f"batteria varta bosch {din_s}" if not moto else f"batteria yuasa {din_s}"
    first_tire = item["misure_pneumatici"].split(",")[0].strip()

    if moto:
        raw_sec = "mantenitore carica batteria moto 12v agm"
        sec_title = "Mantenitore di Carica 12V AGM/Litio"
        raw_ter = f"olio motore filtro {v_name}"
        ter_title = f"Kit Tagliando Olio e Filtro {v_name}"
        raw_acc = "avviatore emergenza moto auto litio"
        acc_title = "Avviatore Portatile di Emergenza al Litio"
    else:
        raw_sec = f"spazzole tergicristallo bosch aerotwin {v_name}"
        sec_title = f"Spazzole Bosch Aerotwin ({item['spazzole_tergicristallo'].split('(')[0].strip()})"
        raw_ter = f"catene neve 7mm konig calze omologate {first_tire}"
        ter_title = f"Catene 7 mm / Calze Omologate ({first_tire})"
        lamp_clean = clean_search_term(item["lampadine_fari"])
        raw_acc = f"lampadine auto osram philips {lamp_clean} omologate" if "led" not in lamp_clean.lower() else "avviatore emergenza auto batteria litio"
        acc_title = f"Lampadine Osram / Philips ({lamp_clean})" if "led" not in lamp_clean.lower() else "Avviatore Portatile di Emergenza 12V"

    tag_s = f"-{suffix}" if suffix else ""
    amz_base = "https" + "://www.amazon.it/s"
    eby_base = "https" + "://www.ebay.it/sch/i.html"

    awin_bat = build_awin_search(AWIN_PARTS_MID, AWIN_PARTS_SEARCH, raw_batt, f"{item['id']}-bat{tag_s}")
    awin_sec = build_awin_search(AWIN_PARTS_MID, AWIN_PARTS_SEARCH, raw_sec, f"{item['id']}-sec{tag_s}")
    awin_ter = build_awin_search(AWIN_TIRES_MID, AWIN_TIRES_SEARCH, first_tire, f"{item['id']}-tire{tag_s}")
    awin_vin = build_awin_deeplink(AWIN_VIN_MID, AWIN_VIN_URL, f"{item['id']}-vin{tag_s}")

    return (
        f"{amz_base}?k={qp(raw_batt)}&tag={AMAZON_TAG}",
        f"{amz_base}?k={qp(raw_batt_top)}&tag={AMAZON_TAG}",
        f"{eby_base}?_nkw={qp(raw_batt)}&mkcid=1&mkrid=724-53478-19255-0&siteid=101&campid={EBAY_CAMPID}&customid={item['id']}-bat{tag_s}&toolid=10001&mkevt=1",
        f"{amz_base}?k={qp(raw_sec)}&tag={AMAZON_TAG}",
        f"{eby_base}?_nkw={qp(raw_sec)}&mkcid=1&mkrid=724-53478-19255-0&siteid=101&campid={EBAY_CAMPID}&customid={item['id']}-sec{tag_s}&toolid=10001&mkevt=1",
        sec_title,
        f"{amz_base}?k={qp(raw_ter)}&tag={AMAZON_TAG}",
        ter_title,
        f"{amz_base}?k={qp(raw_acc)}&tag={AMAZON_TAG}",
        acc_title,
        awin_bat,
        awin_sec,
        awin_ter,
        awin_vin
    )


def get_head_assets(title, desc, canonical_url, extra_head=""):
    fonts_api = "https" + "://fonts.googleapis.com"
    fonts_cdn = "https" + "://fonts.gstatic.com"
    return f"""<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>{title}</title><meta name="description" content="{desc}"><link rel="canonical" href="{canonical_url}"><meta property="og:type" content="website"><meta property="og:locale" content="it_IT"><meta property="og:site_name" content="{NOME_PORTALE}"><meta property="og:title" content="{title}"><meta property="og:description" content="{desc}"><meta property="og:url" content="{canonical_url}"><link rel="preconnect" href="{fonts_api}"><link rel="preconnect" href="{fonts_cdn}" crossorigin><link href="{fonts_api}/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&family=Space+Grotesk:wght@700;800&display=swap" rel="stylesheet"><style>{CORE_CSS}</style>{extra_head}"""


def get_navbar(today_str):
    m = datetime.now().month
    if m in (11, 12, 1, 2, 3):
        season_msg = "<strong>ALLERTA INVERNO &amp; START&amp;STOP:</strong> Verifica spunto batteria a freddo e dotazioni catene 7 mm / calze EN 16662-1."
    else:
        season_msg = "<strong>MANUTENZIONE STAGIONALE:</strong> Controlla l'efficienza delle batterie Start&amp;Stop e la mescola delle spazzole tergicristallo."
    return f"""<div class="season-bar">{season_msg}</div><header class="nav-bar"><div class="nav-in"><a href="/" class="logo-link"><div class="logo-icon"><svg width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z"/></svg></div><div><div style="display:flex;align-items:center;gap:0.4rem"><span class="font-display" style="font-weight:800;font-size:1.15rem;line-height:1;letter-spacing:-0.03em">RicambiAuto</span><span class="tag-orange" style="font-size:10px;padding:1px 6px;border-radius:4px;font-weight:800">CHECK</span></div><span style="font-size:10px;font-weight:600;letter-spacing:0.06em;color:#94a3b8;display:block;margin-top:2px">CONFIGURATORE RICAMBI AUTO &amp; MOTO</span></div></a><div class="nav-menu"><span class="nav-date">Agg. {today_str}</span><a href="/categoria/utilitarie-e-citycar/" class="nav-item">Citycar</a><a href="/categoria/berline-e-compatte/" class="nav-item">Berline</a><a href="/categoria/suv-e-crossover/" class="nav-item">SUV</a><a href="/categoria/auto-ibride/" class="nav-item">Ibride</a><a href="/categoria/moto-e-scooter/" class="nav-item">Moto</a><a href="https://preventivogiusto.vercel.app/?utm_source=ricambiautocheck&amp;utm_medium=navbar" target="_blank" rel="noopener noreferrer" class="nav-item" style="color:#fb923c;font-weight:700">Verifica Preventivo AI</a><a href="/mappa-completa/" class="nav-cta">Catalogo A-Z</a></div></div></header>"""


def get_footer(brands_list, din_list, tires_list):
    brand_links = " &middot; ".join([f'<a href="/marca/{b["slug"]}/">{html.escape(b["name"])}</a>' for b in brands_list[:18]])
    din_links = " &middot; ".join([f'<a href="/batteria/{d["slug"]}/" class="font-mono">{html.escape(d["label"])}</a>' for d in din_list[:15]])
    tire_links = " &middot; ".join([f'<a href="/gomme/{t["slug"]}/" class="font-mono">{html.escape(t["label"])}</a>' for t in tires_list[:15]])
    cat_links = " &middot; ".join([f'<a href="/categoria/{s}/">{m["short"]}</a>' for s, m in CATEGORIES_META.items()])
    prob_links = " &middot; ".join([f'<a href="/problema/{s}/">{m["short"]}</a>' for s, m in PROBLEM_HUBS.items()])
    hub_links = " &middot; ".join([f'<a href="/ricambi/{s}/">{m["short"]}</a>' for s, m in RICAMBI_HUBS.items()])
    return f"""<footer class="site-footer"><div class="shell"><div style="border-bottom:1px solid #1e293b;padding-bottom:1.35rem;margin-bottom:1.35rem;font-size:0.75rem;line-height:1.8"><p style="margin-bottom:0.45rem"><strong style="color:#f8fafc">Segmenti:</strong> {cat_links} &middot; <a href="/mappa-completa/" style="color:#fdba74;font-weight:700">Indice Completo Sito</a></p><p style="margin-bottom:0.45rem"><strong style="color:#f8fafc">Ricambi:</strong> {hub_links}</p><p style="margin-bottom:0.45rem"><strong style="color:#f8fafc">Guide Tecniche:</strong> {prob_links}</p><p style="margin-bottom:0.45rem"><strong style="color:#f8fafc">Costruttori:</strong> {brand_links}</p><p style="margin-bottom:0.45rem"><strong style="color:#f8fafc">Sigle Batteria DIN:</strong> {din_links}</p><p><strong style="color:#f8fafc">Misure Pneumatici:</strong> {tire_links}</p></div><div class="cols-3" style="font-size:0.75rem;line-height:1.65;padding-bottom:1.35rem;border-bottom:1px solid #1e293b"><div><strong style="color:#f8fafc;display:block;margin-bottom:0.3rem">{NOME_PORTALE} Italia</strong>Archivio tecnico indipendente. I marchi automobilistici e motociclistici citati appartengono ai rispettivi proprietari e sono usati al solo scopo descrittivo di compatibilità (Art. 21 CPI).</div><div><strong style="color:#f8fafc;display:block;margin-bottom:0.3rem">Verifica Specifiche</strong>Dati incrociati con tabelle DIN, libretti d'uso e cataloghi ufficiali. <a href="/metodo-di-verifica/" style="color:#fdba74;font-weight:700">Protocollo &rarr;</a></div><div><strong style="color:#f8fafc;display:block;margin-bottom:0.3rem">Trasparenza Affiliazione</strong>{AFFILIATE_DISCLAIMER}</div></div><div style="padding-top:1.1rem;display:flex;flex-wrap:wrap;justify-content:space-between;gap:0.75rem;font-size:0.75rem"><span>&copy; {datetime.now().year} {NOME_PORTALE} &mdash; ricambiautocheck.it</span><div style="display:flex;gap:1rem"><a href="/metodo-di-verifica/">Metodo</a><a href="/privacy-e-note-legali/">Privacy &amp; Note Legali</a><a href="/mappa-completa/">Mappa Sito</a><a href="/" style="color:#fdba74;font-weight:700">Torna su &uarr;</a></div></div></div></footer><div id="gdprBanner" class="cookie-bar"><span>Questo sito non utilizza cookie di profilazione proprietari; i link verso gli store partner utilizzano parametri tecnici di attribuzione affiliata. <a href="/privacy-e-note-legali/" style="color:#fdba74;text-decoration:underline">Informativa</a></span><button type="button" onclick="dismissCookieBar()" class="cta-orange" style="padding:0.4rem 0.85rem;font-size:0.74rem;white-space:nowrap">Ho capito</button></div>"""


def get_buy_sidebar(item, amz_bat, amz_bat_top, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title, page_url, suffix="side", awin_bat="", awin_sec="", awin_ter="", awin_vin=""):
    v_name = format_vehicle_name(item)
    din_s = extract_din_short(item["codice_batteria_din"])
    oem_s = clean_search_term(item["codice_oem"])
    code_js = oem_s.replace("'", "\\'")
    btn_id = f"copyBtn_{suffix}"
    moto = is_moto_or_scooter(item)
    top_brand_label = "Yuasa AGM" if moto else "Varta / Bosch"
    wa_base = "https" + "://api.whatsapp.com/send?text="
    wa_text = urllib.parse.quote(f"Scheda {v_name} - Batteria {din_s} (OEM {oem_s}): {page_url}")
    wa_url = f"{wa_base}{wa_text}"
    amz_s = "https" + "://www.amazon.it/s?k="
    amz_tools = f"{amz_s}{qp('chiave a T snodata 10 13 mm grasso poli batteria')}&tag={AMAZON_TAG}"

    parts_lbl = html.escape(AWIN_PARTS_NAME) if AWIN_PARTS_NAME else "Ricambista Partner"
    tires_lbl = html.escape(AWIN_TIRES_NAME) if AWIN_TIRES_NAME else "Store Pneumatici"
    vin_lbl = html.escape(AWIN_VIN_NAME) if AWIN_VIN_NAME else "carVertical"
    first_tire = item["misure_pneumatici"].split(",")[0].strip()

    awin_bat_btn = f'<a id="sideAwinBatt" href="{awin_bat}" target="_blank" rel="nofollow sponsored noopener" class="cta-awin" style="padding:0.72rem 1rem;font-size:0.82rem">Verifica su {parts_lbl} (30gg) &rarr;</a>' if awin_bat else ""
    awin_sec_btn = f'<a href="{awin_sec}" target="_blank" rel="nofollow sponsored noopener" class="cta-awin" style="padding:0.7rem 1rem;font-size:0.8rem">Verifica su {parts_lbl} &rarr;</a>' if awin_sec else ""
    awin_tire_tile = f'<a href="{awin_ter}" target="_blank" rel="nofollow sponsored noopener" class="tile-green" style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;font-size:0.79rem;font-weight:700;padding:0.75rem 0.95rem"><span>Pneumatici {html.escape(first_tire)} su {tires_lbl}</span><span style="color:var(--emerald-dark);white-space:nowrap">Offerte &rarr;</span></a>' if (awin_ter and not moto) else ""

    vin_block = f"""<div class="vin-card no-print">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:0.4rem;margin-bottom:0.45rem">
            <span class="font-mono" style="font-size:10px;font-weight:700;color:#38bdf8;text-transform:uppercase">CONTROLLO USATO / TELAIO</span>
            <span class="font-mono" style="font-size:10px;color:#94a3b8">{vin_lbl}</span>
        </div>
        <p style="font-size:0.82rem;font-weight:700;margin-bottom:0.35rem">Acquisti una {html.escape(v_name)} usata?</p>
        <p style="font-size:0.74rem;color:#cbd5e1;line-height:1.45;margin-bottom:0.75rem">Verifica chilometraggio reale, eventuali sinistri e richiami ufficiali prima del passaggio di proprietà.</p>
        <a href="{awin_vin}" target="_blank" rel="nofollow sponsored noopener" class="cta-eby" style="padding:0.65rem 0.9rem;font-size:0.78rem">Controlla Targa / VIN su {vin_lbl} &rarr;</a>
    </div>""" if awin_vin else ""

    return f"""<div id="prezzi" style="display:flex;flex-direction:column;gap:1rem">
        <div class="panel no-print" style="border:2px solid var(--cobalt);padding:1.25rem">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;margin-bottom:0.65rem">
                <span class="tag tag-cobalt">01. BATTERIA VERIFICATA</span>
                <span class="font-mono" style="font-weight:800;font-size:0.85rem;color:#16a34a">{html.escape(item['fascia_prezzo_batteria'])}</span>
            </div>
            <h2 id="sideBattTitle" class="font-display" style="font-size:1.1rem;font-weight:800;margin-bottom:0.2rem">Batteria {html.escape(din_s)}</h2>
            <p id="sideBattSub" class="font-mono" style="font-size:0.75rem;color:var(--muted);margin-bottom:0.85rem">{html.escape(item['dimensioni_batteria_mm'])}</p>
            <div style="display:flex;flex-direction:column;gap:0.55rem">
                <a id="sideAmzBattTop" href="{amz_bat_top}" target="_blank" rel="nofollow sponsored noopener" class="cta-amz">Scelta {top_brand_label} su Amazon &rarr;</a>
                <a id="sideAmzBattAll" href="{amz_bat}" target="_blank" rel="nofollow sponsored noopener" class="pill-btn" style="text-align:center;padding:0.65rem;font-size:0.78rem">Tutte le Marche ({html.escape(din_s)}) su Amazon &rarr;</a>
                <a id="sideEbyBatt" href="{eby_bat}" target="_blank" rel="nofollow sponsored noopener" class="cta-eby" style="padding:0.72rem 1rem;font-size:0.82rem">Confronta Prezzi su eBay.it &rarr;</a>
                {awin_bat_btn}
            </div>
            <p style="font-size:10px;color:var(--muted);margin-top:0.65rem;line-height:1.4">Link affiliati: nessun costo extra per te, supporta il database tecnico.</p>
        </div>

        <div class="panel no-print" style="padding:1.25rem">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;margin-bottom:0.6rem">
                <span class="tag">02. MANUTENZIONE</span>
                <span class="font-mono" style="font-weight:700;font-size:0.8rem;color:var(--muted)">{html.escape(item['fascia_prezzo_tergi'])}</span>
            </div>
            <h3 style="font-size:0.95rem;font-weight:800;margin-bottom:0.85rem">{html.escape(sec_title)}</h3>
            <div style="display:flex;flex-direction:column;gap:0.5rem">
                <a href="{amz_sec}" target="_blank" rel="nofollow sponsored noopener" class="cta-orange" style="padding:0.7rem 1rem;font-size:0.8rem">Vedi su Amazon.it &rarr;</a>
                <a href="{eby_sec}" target="_blank" rel="nofollow sponsored noopener" class="cta-carbon" style="padding:0.7rem 1rem;font-size:0.8rem">Vedi su eBay.it &rarr;</a>
                {awin_sec_btn}
            </div>
        </div>

        <div class="panel no-print" style="padding:1.15rem">
            <span class="tag" style="margin-bottom:0.65rem">03. DOTAZIONE &amp; ATTREZZI</span>
            <div style="display:flex;flex-direction:column;gap:0.55rem;margin-top:0.4rem">
                <a id="sideAmzTire" href="{amz_ter}" target="_blank" rel="nofollow sponsored noopener" class="tile-soft" style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;font-size:0.79rem;font-weight:700"><span id="sideAmzTireLbl">{html.escape(ter_title)}</span><span style="color:var(--orange-dark);white-space:nowrap">Amazon &rarr;</span></a>
                {awin_tire_tile}
                <a href="{amz_acc}" target="_blank" rel="nofollow sponsored noopener" class="tile-soft" style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;font-size:0.79rem;font-weight:700"><span>{html.escape(acc_title)}</span><span style="color:var(--orange-dark);white-space:nowrap">Amazon &rarr;</span></a>
                <a href="{amz_tools}" target="_blank" rel="nofollow sponsored noopener" class="tile-soft" style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;font-size:0.79rem;font-weight:700"><span>Kit Chiave 10/13 mm + Grasso Poli</span><span style="color:var(--cobalt);white-space:nowrap">Amazon &rarr;</span></a>
            </div>
        </div>

        {vin_block}

        <div class="tile-green">
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.4rem;margin-bottom:0.65rem">
                <strong style="font-size:11px;text-transform:uppercase;color:#166534">Checklist Pre-Ordine</strong>
                <div class="no-print" style="display:flex;gap:0.35rem">
                    <button type="button" id="{btn_id}" onclick="copyCodeText('{code_js}', '{btn_id}')" class="pill-btn">Copia OEM</button>
                    <a href="{wa_url}" target="_blank" rel="noopener" class="pill-btn" style="color:#166534">WhatsApp</a>
                    <button type="button" onclick="window.print()" class="pill-btn">Stampa / PDF</button>
                </div>
            </div>
            <div style="display:flex;flex-direction:column;gap:0.45rem;font-size:0.75rem">
                <div onclick="togglePreCheck(this)" data-checked="0" style="cursor:pointer;background:#fff;padding:0.6rem 0.75rem;border-radius:0.5rem;border:1px solid #86efac">
                    <div style="display:flex;justify-content:space-between;font-size:10px"><span style="color:var(--muted);font-weight:700">1. SIGLA DIN</span><span class="chk-state font-mono no-print" style="color:#16a34a;font-weight:700">Tocca per confermare</span></div>
                    <strong class="font-mono" style="color:#166534;display:block;margin-top:2px">{html.escape(item['codice_batteria_din'])}</strong>
                </div>
                <div onclick="togglePreCheck(this)" data-checked="0" style="cursor:pointer;background:#fff;padding:0.6rem 0.75rem;border-radius:0.5rem;border:1px solid #86efac">
                    <div style="display:flex;justify-content:space-between;font-size:10px"><span style="color:var(--muted);font-weight:700">2. VANO &amp; POLO</span><span class="chk-state font-mono no-print" style="color:#16a34a;font-weight:700">Tocca per confermare</span></div>
                    <strong class="font-mono" style="display:block;margin-top:2px">{html.escape(item['dimensioni_batteria_mm'])}</strong>
                </div>
                <div onclick="togglePreCheck(this)" data-checked="0" style="cursor:pointer;background:#fff;padding:0.6rem 0.75rem;border-radius:0.5rem;border:1px solid #86efac">
                    <div style="display:flex;justify-content:space-between;font-size:10px"><span style="color:var(--muted);font-weight:700">3. CODICE OEM</span><span class="chk-state font-mono no-print" style="color:#16a34a;font-weight:700">Tocca per confermare</span></div>
                    <strong class="font-mono" style="display:block;margin-top:2px">{html.escape(item['codice_oem'])}</strong>
                </div>
            </div>
        </div>
    </div>"""


def get_related_grid(item, db):
    related = [x for x in db if x["marca"].lower() == item["marca"].lower() and x["id"] != item["id"]]
    if len(related) < 4:
        related.extend([x for x in db if x["categoria"] == item["categoria"] and x["id"] != item["id"] and x not in related][:4 - len(related)])
    return "".join([
        f'<a href="/modello/{r["id"]}/" class="v-card" data-cat="{get_cat_group(r["categoria"])}"><div><span class="tag" style="font-size:10px">{html.escape(r["marca"])}</span><p class="font-display" style="font-weight:800;font-size:0.95rem;margin-top:0.55rem">{html.escape(format_vehicle_name(r))}</p></div><p class="font-mono" style="font-size:0.75rem;color:var(--cobalt);font-weight:700;margin-top:0.65rem">{html.escape(extract_din_short(r["codice_batteria_din"]))} &rarr;</p></a>'
        for r in related[:4]
    ])


def generate_model_page(item, db, brands_list, din_list, tires_list, din_map, today_str):
    amz_bat, amz_bat_top, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title, awin_bat, awin_sec, awin_ter, awin_vin = build_affiliate_links(item)
    brand_slug = brand_key(item)
    cat_slug = get_cat_group(item["categoria"])
    prob_slug = get_problem_hub_for_item(item)
    prob_meta = PROBLEM_HUBS[prob_slug]
    canonical_url = f"{DOMINIO_SITO}/modello/{item['id']}/"

    v_name = format_vehicle_name(item)
    din_s = extract_din_short(item["codice_batteria_din"])
    oem_s = clean_search_term(item["codice_oem"])
    low_p, high_p = parse_price_range(item["fascia_prezzo_batteria"])
    moto = is_moto_or_scooter(item)

    title = f"Batteria {din_s}, Spazzole Tergicristallo e Kit Tagliando {v_name}: Codici OEM e Prezzi"
    desc = f"Scheda tecnica {v_name}: batteria {item['codice_batteria_din']} ({item['dimensioni_batteria_mm']}), spazzole tergicristallo, misure gomme {item['misure_pneumatici']} e prezzi."

    din_slug, din_label = extract_din_group_slug(item["codice_batteria_din"])
    siblings = [s for s in din_map.get(din_slug, {}).get("items", []) if s["id"] != item["id"]]
    sibling_html = ""
    if siblings:
        sib_links = ", ".join([f'<a href="/modello/{s["id"]}/" style="font-weight:700;color:var(--cobalt);text-decoration:underline">{html.escape(format_vehicle_name(s))}</a>' for s in siblings[:6]])
        sibling_html = f'<div class="tile-soft" style="border-left:4px solid var(--cobalt);margin-bottom:1.25rem;font-size:0.8rem;color:var(--muted)"><strong style="color:var(--text)">Compatibilità Incrociata:</strong> il formato batteria <a href="/batteria/{din_slug}/" class="font-mono" style="font-weight:700;color:var(--cobalt);text-decoration:underline">{html.escape(din_label)}</a> è montato anche su {sib_links}.</div>'

    tire_objs = extract_tire_sizes(item["misure_pneumatici"])
    tire_links_html = " &middot; ".join([f'<a href="/gomme/{t["slug"]}/" class="font-mono" style="color:var(--cobalt);font-weight:700;text-decoration:underline">{html.escape(t["label"])}</a>' for t in tire_objs]) if tire_objs else html.escape(item["misure_pneumatici"])

    tire_buttons = "".join([
        f'<button type="button" onclick="selectVehicleTire(\'{html.escape(t["label"])}\', this)" class="tire-pill pill-btn font-mono" style="padding:0.42rem 0.75rem">{html.escape(t["label"])}</button>'
        for t in tire_objs
    ])
    tire_selector_block = f"""<div style="margin-top:0.85rem;padding-top:0.85rem;border-top:1px solid var(--border)">
        <span style="font-size:11px;font-weight:700;color:var(--muted);display:block;margin-bottom:0.45rem">2. Seleziona la misura gomma riportata sul libretto per catene o calze neve:</span>
        <div style="display:flex;flex-wrap:wrap;gap:0.45rem">{tire_buttons}</div>
        <p id="tireCfgOut" class="hidden" style="font-size:0.78rem;font-weight:700;margin-top:0.55rem;color:var(--cobalt)"></p>
    </div>""" if (tire_objs and not moto) else ""

    v_name_js = json.dumps(v_name)
    din_s_js = json.dumps(din_s)
    amz_tag_js = json.dumps(AMAZON_TAG)
    eby_camp_js = json.dumps(EBAY_CAMPID)
    item_id_js = json.dumps(item["id"])
    amz_s_js = json.dumps("https" + "://www.amazon.it/s?k=")
    eby_s_js = json.dumps("https" + "://www.ebay.it/sch/i.html?_nkw=")

    quick_cfg_html = f"""<div class="panel no-print" style="padding:1.25rem;margin-bottom:1.25rem;border:1px solid var(--border-strong);background:#fff">
        <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.5rem;margin-bottom:0.65rem">
            <strong class="font-display" style="font-size:0.95rem">Configuratore Rapido Allestimento {html.escape(v_name)}</strong>
            <span class="tag tag-orange" style="color:var(--orange-dark);background:#fff7ed;border-color:#fed7aa">Aggiorna i link store</span>
        </div>
        <div>
            <span style="font-size:11px;font-weight:700;color:var(--muted);display:block;margin-bottom:0.45rem">1. Il tuo veicolo ha il sistema Start&amp;Stop (o motorizzazione Hybrid)?</span>
            <div style="display:flex;flex-wrap:wrap;gap:0.45rem">
                <button type="button" onclick="selectStartStop('efb', this)" class="ss-pill pill-btn" style="padding:0.45rem 0.85rem">Sì, con Start&amp;Stop / Hybrid (EFB / AGM)</button>
                <button type="button" onclick="selectStartStop('std', this)" class="ss-pill pill-btn" style="padding:0.45rem 0.85rem">No, avviamento tradizionale a chiave</button>
            </div>
            <p id="ssCfgOut" class="hidden" style="font-size:0.78rem;font-weight:700;margin-top:0.55rem;color:#166534"></p>
        </div>
        {tire_selector_block}
    </div>
    <script>
    var CFG_V = {v_name_js}, CFG_DIN = {din_s_js}, CFG_TAG = {amz_tag_js}, CFG_EBY = {eby_camp_js}, CFG_ID = {item_id_js}, AMZ_S = {amz_s_js}, EBY_S = {eby_s_js};
    function selectStartStop(mode, btn) {{
        document.querySelectorAll('.ss-pill').forEach(function(b) {{ b.classList.remove('pill-active'); }});
        btn.classList.add('pill-active');
        var qAll = mode === 'efb' ? ('batteria ' + CFG_V + ' ' + CFG_DIN + ' EFB AGM Start Stop') : ('batteria ' + CFG_V + ' ' + CFG_DIN);
        var qTop = mode === 'efb' ? ('batteria varta bosch ' + CFG_DIN + ' EFB AGM') : ('batteria varta bosch ' + CFG_DIN);
        var uAll = AMZ_S + encodeURIComponent(qAll) + '&tag=' + CFG_TAG;
        var uTop = AMZ_S + encodeURIComponent(qTop) + '&tag=' + CFG_TAG;
        var uEby = EBY_S + encodeURIComponent(qAll) + '&mkcid=1&mkrid=724-53478-19255-0&siteid=101&campid=' + CFG_EBY + '&customid=' + CFG_ID + '-bat-' + mode + '&toolid=10001&mkevt=1';
        var elTop = document.getElementById('sideAmzBattTop'); if (elTop) elTop.href = uTop;
        var elAll = document.getElementById('sideAmzBattAll'); if (elAll) elAll.href = uAll;
        var elEby = document.getElementById('sideEbyBatt'); if (elEby) elEby.href = uEby;
        var out = document.getElementById('ssCfgOut');
        if (out) {{
            out.textContent = mode === 'efb'
                ? 'Link aggiornati su tecnologia EFB/AGM rinforzata per cicli Start&Stop.'
                : 'Link aggiornati su batteria standard (' + CFG_DIN + ') per motori senza Start&Stop.';
            out.classList.remove('hidden');
        }}
    }}
    function selectVehicleTire(tireLabel, btn) {{
        document.querySelectorAll('.tire-pill').forEach(function(b) {{ b.classList.remove('pill-active'); }});
        btn.classList.add('pill-active');
        var isLargeRim = /R1[6789]|R20/.test(tireLabel);
        var qTire = isLargeRim ? ('catene neve 7mm konig calze omologate ' + tireLabel) : ('catene neve 9mm 7mm omologate ' + tireLabel);
        var uTire = AMZ_S + encodeURIComponent(qTire) + '&tag=' + CFG_TAG;
        var elTire = document.getElementById('sideAmzTire'); if (elTire) elTire.href = uTire;
        var elLbl = document.getElementById('sideAmzTireLbl');
        if (elLbl) elLbl.textContent = (isLargeRim ? 'Catene 7 mm / Calze (' : 'Catene / Calze Omologate (') + tireLabel + ')';
        var out = document.getElementById('tireCfgOut');
        if (out) {{
            out.textContent = isLargeRim
                ? 'Cerchio ' + tireLabel + ': consigliate maglie slim 7 mm o calze omologate EN 16662-1 (link store aggiornato).'
                : 'Misura ' + tireLabel + ': compatibile con catene 9 mm o 7 mm omologate EN 16662-1 (link store aggiornato).';
            out.classList.remove('hidden');
        }}
    }}
    </script>"""

    ah_base = extract_ah_value(item["codice_batteria_din"])
    cca_base = extract_cca_value(item["codice_batteria_din"])
    calc_html = f"""<div id="calcolatore" class="panel no-print" style="padding:1.35rem;margin-bottom:1.5rem">
        <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:0.5rem;margin-bottom:0.45rem"><strong style="font-size:0.8rem;text-transform:uppercase">Calcolatore Capacità (Ah) &amp; Spunto (CCA)</strong><span class="tag tag-green">Standard: {ah_base}Ah / {cca_base}A</span></div>
        <p style="font-size:0.8rem;color:var(--muted);margin-bottom:0.75rem">Verifica subito se la batteria che stai valutando ha spunto sufficiente per {html.escape(v_name)}:</p>
        <div style="display:flex;flex-wrap:wrap;gap:0.5rem">
            <input type="number" id="inAh" placeholder="Ah nuova (es. {ah_base + 5})" style="flex:1;min-width:135px;padding:0.6rem 0.8rem;border-radius:0.5rem;border:1px solid var(--border-strong);background:var(--surface-alt);font-size:0.85rem">
            <input type="number" id="inCca" placeholder="Spunto A (es. {cca_base + 40})" style="flex:1;min-width:135px;padding:0.6rem 0.8rem;border-radius:0.5rem;border:1px solid var(--border-strong);background:var(--surface-alt);font-size:0.85rem">
            <button type="button" onclick="checkAutoBatt({ah_base}, {cca_base})" class="cta-carbon" style="padding:0.6rem 1.05rem;font-size:0.78rem">Verifica</button>
        </div>
        <p id="battCalcOut" class="hidden tile-green" style="font-size:0.8rem;font-weight:700;margin-top:0.75rem"></p>
    </div>
    <script>function checkAutoBatt(minAh,minCca){{var a=parseFloat(document.getElementById('inAh').value),c=parseFloat(document.getElementById('inCca').value),o=document.getElementById('battCalcOut');if(!a||!c){{o.textContent='Inserisci entrambi i valori numerici (Ah e Spunto in Ampere).';o.style.background='#fef2f2';o.style.color='#991b1b';o.classList.remove('hidden');return;}}if(a<minAh||c<minCca){{o.textContent='ATTENZIONE: capacità o spunto inferiore allo standard ('+minAh+'Ah / '+minCca+'A). Rischio difficoltà avviamento a freddo.';o.style.background='#fef2f2';o.style.color='#991b1b';}}else{{var extra=Math.round(((c-minCca)/minCca)*100);o.textContent='COMPATIBILITÀ VERIFICATA: spunto pari o superiore (+'+extra+'% rispetto al minimo '+minCca+'A). Controlla solo misure vano e tecnologia EFB/AGM.';o.style.background='#f0fdf4';o.style.color='#166534';}}o.classList.remove('hidden');}}</script>"""

    faq_schema, faq_html = [], ""
    for f in item["faq_ai"]:
        faq_schema.append({"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}})
        faq_html += f'<div class="tile-soft" style="margin-bottom:0.75rem"><h3 style="font-size:0.95rem;font-weight:700"><span class="font-mono" style="color:var(--orange-dark);margin-right:0.45rem">Q.</span>{html.escape(f["q"])}</h3><p style="font-size:0.85rem;color:var(--muted);margin-top:0.4rem;line-height:1.6">{html.escape(f["a"])}</p></div>'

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
    sidebar_html = get_buy_sidebar(item, amz_bat, amz_bat_top, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title, canonical_url, suffix="model", awin_bat=awin_bat, awin_sec=awin_sec, awin_ter=awin_ter, awin_vin=awin_vin)

    return f"""<!DOCTYPE html><html lang="it"><head>{head_html}</head><body class="has-cmp">{get_navbar(today_str)}
    <section class="sub-hero"><div class="shell">
        <nav style="font-size:0.75rem;color:var(--muted);margin-bottom:0.75rem;overflow-x:auto;white-space:nowrap"><a href="/">Catalogo</a> / <a href="/categoria/{cat_slug}/">{CATEGORIES_META[cat_slug]['short']}</a> / <a href="/marca/{brand_slug}/">{html.escape(item['marca'])}</a> / <strong style="color:var(--text)">{html.escape(v_name)}</strong></nav>
        <div style="display:flex;flex-wrap:wrap;gap:0.45rem;margin-bottom:0.75rem">
            <span class="tag tag-green">Verificato {verified_label()}</span>
            <a href="/categoria/{cat_slug}/" class="tag">{html.escape(item['categoria'])}</a>
            <a href="/problema/{prob_slug}/" class="tag tag-red-light">{html.escape(prob_meta['short'])}</a>
        </div>
        <h1 class="font-display" style="font-size:1.95rem;font-weight:800;line-height:1.18">Batteria, Tergicristalli e Catene {html.escape(v_name)}</h1>
        <p style="color:var(--muted);font-size:0.92rem;margin-top:0.5rem;max-width:52rem">Specifiche tecniche verificate per sigla batteria DIN (<strong class="font-mono" style="color:var(--text)">{html.escape(din_s)}</strong>), dimensioni alloggiamento, spazzole tergicristallo e pneumatici omologati.</p>
        {get_vehicle_nav_tabs(item, "scheda")}
    </div></section>

    <main class="shell" style="padding-top:1.75rem;padding-bottom:2rem">
        <div class="dash-grid">
            <div>
                {get_ten_second_verify_box(item)}

                <div class="tile-alert" style="margin-bottom:1.25rem">
                    <div style="display:flex;align-items:center;gap:0.45rem;margin-bottom:0.35rem">
                        <span class="tag-red" style="font-size:10px;padding:2px 7px;border-radius:4px;font-weight:800">ATTENZIONE COMPATIBILITÀ</span>
                        <strong style="font-size:0.8rem;color:#991b1b">Nota tecnica prima dell'ordine</strong>
                    </div>
                    <p style="font-size:0.85rem;color:#7f1d1d;line-height:1.55">{html.escape(item['avviso_compatibilita'])}</p>
                </div>

                {quick_cfg_html}

                {get_model_store_table(item, amz_bat, eby_bat, 'model')}
                {get_model_kit_box(item, 'model')}

                <div class="cols-2" style="margin-bottom:1.25rem">
                    <div class="panel" style="padding:1rem"><span style="font-size:10px;font-weight:700;color:var(--muted);text-transform:uppercase">Sigla Batteria DIN</span><p class="font-mono" style="font-size:0.88rem;font-weight:700;color:var(--cobalt);margin-top:0.25rem"><a href="/batteria/{din_slug}/" style="text-decoration:underline">{html.escape(item['codice_batteria_din'])}</a></p></div>
                    <div class="panel" style="padding:1rem"><span style="font-size:10px;font-weight:700;color:var(--muted);text-transform:uppercase">Dimensioni &amp; Polo</span><p class="font-mono" style="font-size:0.85rem;font-weight:700;margin-top:0.25rem">{html.escape(item['dimensioni_batteria_mm'])}</p></div>
                    <div class="panel" style="padding:1rem"><span style="font-size:10px;font-weight:700;color:var(--muted);text-transform:uppercase">Spazzole Tergicristallo</span><p style="font-size:0.82rem;font-weight:700;margin-top:0.25rem">{html.escape(item['spazzole_tergicristallo'])}</p></div>
                    <div class="panel" style="padding:1rem"><span style="font-size:10px;font-weight:700;color:var(--muted);text-transform:uppercase">Pneumatici a Libretto</span><p style="font-size:0.85rem;font-weight:700;margin-top:0.25rem">{tire_links_html}</p></div>
                </div>

                {sibling_html}
                {get_vehicle_blueprint_svg(item)}

                <div id="specifiche" class="data-box">
                    <div class="data-hdr"><strong style="font-size:0.78rem;text-transform:uppercase">Scheda Tecnica Completa {html.escape(v_name)}</strong><span class="font-mono" style="font-size:11px;color:var(--muted)">OEM: {html.escape(oem_s)}</span></div>
                    <table class="data-tbl"><tbody>
                        <tr><th style="width:36%">Veicolo</th><td style="font-weight:700">{html.escape(v_name)}</td></tr>
                        <tr><th>Batteria Standard / Start&amp;Stop</th><td class="font-mono" style="color:var(--cobalt);font-weight:700">{html.escape(item['codice_batteria_din'])}</td></tr>
                        <tr><th>Codici OEM Equivalenti</th><td class="font-mono">{html.escape(item['codice_oem'])}</td></tr>
                        <tr><th>Misure Vano &amp; Polarità</th><td class="font-mono">{html.escape(item['dimensioni_batteria_mm'])}</td></tr>
                        <tr><th>Spazzole Tergicristallo</th><td>{html.escape(item['spazzole_tergicristallo'])}</td></tr>
                        <tr><th>Misure Pneumatici (Catene/Calze)</th><td>{tire_links_html}</td></tr>
                        <tr><th>Lampadine Fari Anteriori</th><td>{html.escape(item['lampadine_fari'])}</td></tr>
                    </tbody></table>
                </div>

                <div id="confronto" class="data-box">
                    <div class="data-hdr"><strong style="font-size:0.78rem;text-transform:uppercase">Confronto Costi: Banco Ricambista vs Acquisto Online</strong><span class="tag tag-green">Risparmio 35–45%</span></div>
                    <table class="data-tbl mob-stack"><thead><tr><th>Ricambio</th><th>Officina / Banco Fisico</th><th style="color:#16a34a">Amazon / eBay</th></tr></thead><tbody>
                        <tr><td data-lbl="Ricambio" style="font-weight:600">Batteria {html.escape(din_s)}</td><td data-lbl="Officina">€135 – €220</td><td data-lbl="Online" class="font-mono" style="color:#16a34a;font-weight:700">{html.escape(item['fascia_prezzo_batteria'])}</td></tr>
                        <tr><td data-lbl="Ricambio" style="font-weight:600">Spazzole Tergicristallo</td><td data-lbl="Officina">€38 – €52</td><td data-lbl="Online" class="font-mono" style="color:#16a34a;font-weight:700">{html.escape(item['fascia_prezzo_tergi'])}</td></tr>
                        <tr><td data-lbl="Ricambio" style="font-weight:600">Catene / Calze Omologate</td><td data-lbl="Officina">€75 – €135</td><td data-lbl="Online" class="font-mono" style="color:#16a34a;font-weight:700">{html.escape(item['fascia_prezzo_catene'])}</td></tr>
                    </tbody></table>
                </div>

                {calc_html}

                <div class="panel no-print" style="padding:1.35rem;margin-bottom:1.5rem;border-left:4px solid var(--orange);display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.75rem">
                    <div style="flex:1;min-width:220px"><span style="font-size:10px;font-weight:800;text-transform:uppercase;color:var(--orange-dark)">Diagnosi &amp; Montaggio</span><p style="font-size:0.85rem;font-weight:700;margin-top:0.2rem">{html.escape(item['sintomo_guasto_ai'])}</p></div>
                    <div style="display:flex;gap:0.5rem"><a href="/diagnosi/errori-{item['id']}/" class="pill-btn" style="padding:0.55rem 0.85rem">Sintomi</a><a href="/guida/sostituzione-{item['id']}/" class="cta-orange" style="padding:0.55rem 0.95rem;font-size:0.78rem">Guida Sostituzione &rarr;</a></div>
                </div>

                <div class="panel" style="padding:1.5rem;margin-bottom:1.5rem">
                    <h2 class="font-display" style="font-size:1.2rem;font-weight:800;margin-bottom:0.6rem">Note Tecniche di Installazione</h2>
                    <p style="color:var(--muted);font-size:0.9rem;line-height:1.68">{html.escape(item['nota_tecnica_ai'])}</p>
                </div>

                <div class="panel" style="padding:1.5rem">
                    <h2 class="font-display" style="font-size:1.2rem;font-weight:800;margin-bottom:0.85rem">Domande Frequenti su {html.escape(v_name)}</h2>
                    {faq_html}
                </div>
            </div>

            <aside class="sticky-side">{sidebar_html}</aside>
        </div>

        <div class="no-print" style="margin-top:2.25rem"><h2 style="font-size:0.8rem;font-weight:800;text-transform:uppercase;color:var(--muted);margin-bottom:0.85rem">Modelli correlati della stessa marca: {html.escape(item['marca'])} &middot; <a href="/marca/{brand_slug}/" style="color:var(--text);text-decoration:underline">vedi tutti</a></h2><div class="cols-4">{get_related_grid(item, db)}</div></div>
    </main>

    {get_footer(brands_list, din_list, tires_list)}
    <div id="cmpBar" class="cmp-bar no-print"><a href="#tabella-store" class="cmp-go" onclick="return goCompare(event)">Confronta Prezzi &darr;</a><button type="button" class="cmp-x" aria-label="Chiudi barra" onclick="closeCmpBar()">&times;</button></div>
    {COMMON_JS}
</body></html>"""


def generate_wiper_page(item, db, brands_list, din_list, tires_list, today_str):
    amz_bat, amz_bat_top, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title, awin_bat, awin_sec, awin_ter, awin_vin = build_affiliate_links(item, suffix="tergi")
    brand_slug = brand_key(item)
    v_name = format_vehicle_name(item)
    tergi_raw = item["spazzole_tergicristallo"]
    tergi_clean = tergi_raw.split("(")[0].strip()
    low_p, high_p = parse_price_range(item["fascia_prezzo_tergi"])
    canonical_url = f"{DOMINIO_SITO}/tergicristalli/{item['id']}/"

    title = f"Spazzole Tergicristallo {v_name}: Misure in mm, Attacco e Prezzi ({today_str})"
    desc = f"Misure esatte spazzole tergicristallo anteriori per {v_name}: {tergi_raw}. Confronto Bosch Aerotwin e Valeo Silencio con guida montaggio."

    schema_ctx = "https" + "://schema.org"
    schemas = json.dumps({
        "@context": schema_ctx,
        "@graph": [
            {"@type": "Product", "name": f"Spazzole Tergicristallo {v_name}", "description": desc, "brand": {"@type": "Brand", "name": item["marca"]}, "offers": {"@type": "AggregateOffer", "priceCurrency": "EUR", "lowPrice": low_p, "highPrice": high_p, "offerCount": "4", "availability": f"{schema_ctx}/InStock"}},
            {"@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": f"Quali sono le misure delle spazzole tergicristallo di {v_name}?", "acceptedAnswer": {"@type": "Answer", "text": f"Le spazzole anteriori per {v_name} hanno misura {tergi_raw}."}},
                {"@type": "Question", "name": f"Come si sostituiscono i tergicristalli su {v_name}?", "acceptedAnswer": {"@type": "Answer", "text": "Solleva il braccio dal parabrezza proteggendo il vetro con un panno, sgancia l'adattatore centrale e inserisci la nuova spazzola fino allo scatto."}}
            ]},
            {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Catalogo", "item": f"{DOMINIO_SITO}/"}, {"@type": "ListItem", "position": 2, "name": v_name, "item": f"{DOMINIO_SITO}/modello/{item['id']}/"}, {"@type": "ListItem", "position": 3, "name": "Spazzole Tergicristallo", "item": canonical_url}]}
        ]
    }, ensure_ascii=False)

    sidebar_html = get_buy_sidebar(item, amz_bat, amz_bat_top, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title, canonical_url, suffix="tergi", awin_bat=awin_bat, awin_sec=awin_sec, awin_ter=awin_ter, awin_vin=awin_vin)

    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(desc), canonical_url, f'<script type="application/ld+json">{schemas}</script>')}</head><body>{get_navbar(today_str)}
    <section class="sub-hero"><div class="shell">
        <nav style="font-size:0.75rem;color:var(--muted);margin-bottom:0.65rem"><a href="/">Catalogo</a> / <a href="/marca/{brand_slug}/">{html.escape(item['marca'])}</a> / <a href="/modello/{item['id']}/">{html.escape(v_name)}</a> / <strong style="color:var(--text)">Tergicristalli</strong></nav>
        <span class="tag tag-cobalt">MISURE &amp; INNESTO VERIFICATI</span>
        <h1 class="font-display" style="font-size:1.9rem;font-weight:800;margin-top:0.6rem">Spazzole Tergicristallo {html.escape(v_name)}: Misure e Attacco</h1>
        <p style="color:var(--muted);font-size:0.9rem;margin-top:0.4rem">Lunghezze ufficiali lato guida e passeggero (<strong style="color:var(--text)">{html.escape(tergi_clean)}</strong>) e schema meccanico del braccio per ordinare il kit senza errori.</p>
        {get_vehicle_nav_tabs(item, "tergi")}
    </div></section>

    <main class="shell" style="padding-top:1.75rem;padding-bottom:2rem">
        <div class="dash-grid">
            <div>
                <div class="panel" style="border:2px solid var(--orange);padding:1.35rem;margin-bottom:1.35rem">
                    <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.5rem;margin-bottom:0.65rem">
                        <span class="tag tag-green">KIT ANTERIORE COMPATIBILE</span>
                        <span class="font-mono" style="font-weight:800;color:#16a34a">{html.escape(item['fascia_prezzo_tergi'])}</span>
                    </div>
                    <h2 class="font-display" style="font-size:1.2rem;font-weight:800;margin-bottom:0.35rem">{html.escape(tergi_raw)}</h2>
                    <p style="font-size:0.84rem;color:var(--muted);margin-bottom:1rem">Kit spazzole flat aerodinamiche pronte al montaggio (Bosch Aerotwin / Valeo Silencio) con adattatore preinstallato per {html.escape(v_name)}.</p>
                    <div class="cols-2">
                        <a href="{amz_sec}" target="_blank" rel="nofollow sponsored noopener" class="cta-amz">Acquista Bosch Aerotwin su Amazon &rarr;</a>
                        <a href="{eby_sec}" target="_blank" rel="nofollow sponsored noopener" class="cta-eby">Confronta Offerte su eBay.it &rarr;</a>
                    </div>
                </div>

                {get_model_store_table(item, amz_sec, eby_sec, 'tergi')}
                {get_model_kit_box(item, 'tergi')}

                {get_wiper_connector_svg(tergi_raw)}

                <div class="data-box">
                    <div class="data-hdr"><strong style="font-size:0.78rem;text-transform:uppercase">Specifiche Tergicristalli {html.escape(v_name)}</strong></div>
                    <table class="data-tbl"><tbody>
                        <tr><th style="width:36%">Veicolo</th><td style="font-weight:700">{html.escape(v_name)}</td></tr>
                        <tr><th>Misure e Tipo Innesto</th><td style="font-weight:700;color:var(--cobalt)">{html.escape(tergi_raw)}</td></tr>
                        <tr><th>Tecnologia Consigliata</th><td>Spazzola Flat Aerodinamica (senza archetto metallico)</td></tr>
                        <tr><th>Fascia Prezzo Online</th><td class="font-mono" style="color:#16a34a;font-weight:700">{html.escape(item['fascia_prezzo_tergi'])} (contro €38–€52 in ricambisteria)</td></tr>
                    </tbody></table>
                </div>

                <div class="panel" style="padding:1.45rem;margin-bottom:1.35rem">
                    <h2 class="font-display" style="font-size:1.15rem;font-weight:800;margin-bottom:0.75rem">Procedura Rapida di Sostituzione (3 Minuti)</h2>
                    <div class="tile-soft" style="margin-bottom:0.65rem;font-size:0.85rem"><strong>1. Proteggi il parabrezza:</strong> Appoggia un panno piegato sul vetro sotto i bracci tergicristallo per evitare urti accidentali mentre il braccio è sollevato senza spazzola.</div>
                    <div class="tile-soft" style="margin-bottom:0.65rem;font-size:0.85rem"><strong>2. Sgancia la vecchia spazzola:</strong> Segui lo schema dell'innesto sopra per sbloccare l'adattatore centrale e sfilare la spazzola usurata.</div>
                    <div class="tile-soft" style="font-size:0.85rem"><strong>3. Inserisci la nuova fino allo scatto:</strong> Monta la spazzola più lunga sul lato guidatore e la più corta sul lato passeggero, verificando lo scatto del blocco.</div>
                </div>

                <div class="tile-alert"><strong style="font-size:0.8rem;color:#991b1b;display:block;margin-bottom:0.25rem">Promemoria Tecnico Veicolo</strong><p style="font-size:0.83rem;color:#7f1d1d">{html.escape(item['avviso_compatibilita'])}</p></div>
            </div>
            <aside class="sticky-side">{sidebar_html}</aside>
        </div>
        <div class="no-print" style="margin-top:2rem"><div class="cols-4">{get_related_grid(item, db)}</div></div>
    </main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>"""


def generate_chains_page(item, db, brands_list, din_list, tires_list, today_str):
    amz_bat, amz_bat_top, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title, awin_bat, awin_sec, awin_ter, awin_vin = build_affiliate_links(item, suffix="catene")
    brand_slug = brand_key(item)
    v_name = format_vehicle_name(item)
    tire_objs = extract_tire_sizes(item["misure_pneumatici"])
    low_p, high_p = parse_price_range(item["fascia_prezzo_catene"])
    canonical_url = f"{DOMINIO_SITO}/catene-neve/{item['id']}/"

    title = f"Catene da Neve e Calze Omologate {v_name}: Misure Gomme e 7 mm ({today_str})"
    desc = f"Guida catene da neve 7 mm, 9 mm e calze omologate EN 16662-1 per {v_name} (gomme {item['misure_pneumatici']}). Verifica compatibilità cerchi."

    amz_s = "https" + "://www.amazon.it/s?k="
    tire_cards = ""
    for t in tire_objs:
        is_large = bool(re.search(r"R1[6789]|R20", t["label"]))
        spec_txt = "Cerchio grande / passaruota stretto: consigliate catene slim da 7 mm oppure calze omologate EN 16662-1." if is_large else "Misura compatibile con catene standard da 9 mm, slim da 7 mm o calze omologate EN 16662-1."
        q_7 = qp(f"catene da neve 7mm konig {t['label']} omologate")
        q_c = qp(f"calze da neve omologate EN 16662-1 {t['label']}")
        u_7 = f"{amz_s}{q_7}&tag={AMAZON_TAG}"
        u_c = f"{amz_s}{q_c}&tag={AMAZON_TAG}"
        tire_cards += f"""<div class="panel" style="padding:1.25rem;margin-bottom:1rem;border-left:4px solid {'var(--orange)' if is_large else 'var(--emerald)'}">
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.5rem;margin-bottom:0.45rem">
                <a href="/gomme/{t['slug']}/" class="font-mono" style="font-size:1.1rem;font-weight:800;color:var(--cobalt);text-decoration:underline">{html.escape(t['label'])}</a>
                <span class="tag {'tag-red-light' if is_large else 'tag-green'}">{'CONSIGLIATO 7 MM / CALZE' if is_large else 'CATENABILE 9 MM / 7 MM'}</span>
            </div>
            <p style="font-size:0.84rem;color:var(--muted);margin-bottom:0.85rem">{spec_txt}</p>
            <div class="cols-2">
                <a href="{u_7}" target="_blank" rel="nofollow sponsored noopener" class="cta-amz" style="padding:0.68rem 0.95rem;font-size:0.8rem">Catene 7 mm ({html.escape(t['label'])}) Amazon &rarr;</a>
                <a href="{u_c}" target="_blank" rel="nofollow sponsored noopener" class="cta-eby" style="padding:0.68rem 0.95rem;font-size:0.8rem">Calze Omologate EN 16662-1 &rarr;</a>
            </div>
        </div>"""

    schema_ctx = "https" + "://schema.org"
    schemas = json.dumps({
        "@context": schema_ctx,
        "@graph": [
            {"@type": "Product", "name": f"Catene da Neve e Calze Omologate {v_name}", "description": desc, "brand": {"@type": "Brand", "name": item["marca"]}, "offers": {"@type": "AggregateOffer", "priceCurrency": "EUR", "lowPrice": low_p, "highPrice": high_p, "offerCount": "4", "availability": f"{schema_ctx}/InStock"}},
            {"@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": f"Che catene da neve monta {v_name}?", "acceptedAnswer": {"@type": "Answer", "text": f"Le misure pneumatici previste per {v_name} sono {item['misure_pneumatici']}. Sui cerchi da 16 pollici o superiori è consigliabile usare maglie slim da 7 mm o calze omologate EN 16662-1."}},
                {"@type": "Question", "name": "Le calze da neve sono omologate in Italia al posto delle catene?", "acceptedAnswer": {"@type": "Answer", "text": "Sì, le calze da neve omologate secondo la norma UNI EN 16662-1 sono equiparate alle catene metalliche dal Codice della Strada italiano."}}
            ]},
            {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Catalogo", "item": f"{DOMINIO_SITO}/"}, {"@type": "ListItem", "position": 2, "name": v_name, "item": f"{DOMINIO_SITO}/modello/{item['id']}/"}, {"@type": "ListItem", "position": 3, "name": "Catene da Neve", "item": canonical_url}]}
        ]
    }, ensure_ascii=False)

    sidebar_html = get_buy_sidebar(item, amz_bat, amz_bat_top, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title, canonical_url, suffix="catene", awin_bat=awin_bat, awin_sec=awin_sec, awin_ter=awin_ter, awin_vin=awin_vin)

    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(desc), canonical_url, f'<script type="application/ld+json">{schemas}</script>')}</head><body>{get_navbar(today_str)}
    <section class="sub-hero"><div class="shell">
        <nav style="font-size:0.75rem;color:var(--muted);margin-bottom:0.65rem"><a href="/">Catalogo</a> / <a href="/marca/{brand_slug}/">{html.escape(item['marca'])}</a> / <a href="/modello/{item['id']}/">{html.escape(v_name)}</a> / <strong style="color:var(--text)">Catene &amp; Calze Neve</strong></nav>
        <span class="tag tag-green">OMOLOGAZIONE UNI EN 16662-1</span>
        <h1 class="font-display" style="font-size:1.9rem;font-weight:800;margin-top:0.6rem">Catene da Neve e Calze Omologate {html.escape(v_name)}</h1>
        <p style="color:var(--muted);font-size:0.9rem;margin-top:0.4rem">Seleziona la misura del pneumatico riportata sulla spalla della gomma (<strong class="font-mono" style="color:var(--text)">{html.escape(item['misure_pneumatici'])}</strong>) per verificare lo spessore consentito.</p>
        {get_vehicle_nav_tabs(item, "catene")}
    </div></section>

    <main class="shell" style="padding-top:1.75rem;padding-bottom:2rem">
        <div class="dash-grid">
            <div>
                <div class="tile-alert" style="margin-bottom:1.25rem">
                    <strong style="font-size:0.8rem;color:#991b1b;display:block;margin-bottom:0.25rem">Verifica Catenabilità sul Libretto Uso e Manutenzione</strong>
                    <p style="font-size:0.83rem;color:#7f1d1d">{html.escape(item['avviso_compatibilita'])}</p>
                </div>

                {tire_cards}

                <div class="data-box">
                    <div class="data-hdr"><strong style="font-size:0.78rem;text-transform:uppercase">Confronto Soluzioni Invernali Omologate</strong></div>
                    <table class="data-tbl mob-stack"><thead><tr><th>Tipologia</th><th>Ingombro Interno</th><th>Ideale Per</th></tr></thead><tbody>
                        <tr><td data-lbl="Tipologia" style="font-weight:700">Catene Slim 7 mm (es. König K-Slim)</td><td data-lbl="Ingombro" class="font-mono">7 mm</td><td data-lbl="Ideale Per">Cerchi in lega con spazio ridotto tra gomma e ammortizzatore</td></tr>
                        <tr><td data-lbl="Tipologia" style="font-weight:700">Calze da Neve (UNI EN 16662-1)</td><td data-lbl="Ingombro" class="font-mono">~1-2 mm (tessuto)</td><td data-lbl="Ideale Per">Auto dichiarate non catenabili a libretto e montaggio rapido in 2 minuti</td></tr>
                        <tr><td data-lbl="Tipologia" style="font-weight:700">Catene Standard 9 mm</td><td data-lbl="Ingombro" class="font-mono">9 mm</td><td data-lbl="Ideale Per">Cerchi da 14/15 pollici con passaruota ampio</td></tr>
                    </tbody></table>
                </div>
            </div>
            <aside class="sticky-side">{sidebar_html}</aside>
        </div>
        <div class="no-print" style="margin-top:2rem"><div class="cols-4">{get_related_grid(item, db)}</div></div>
    </main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>"""


def generate_guide_page(item, db, brands_list, din_list, tires_list, today_str):
    amz_bat, amz_bat_top, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title, awin_bat, awin_sec, awin_ter, awin_vin = build_affiliate_links(item, suffix="guida")
    brand_slug = brand_key(item)
    v_name = format_vehicle_name(item)
    din_s = extract_din_short(item["codice_batteria_din"])
    steps = item["guida_passi_ai"]
    canonical_url = f"{DOMINIO_SITO}/guida/sostituzione-{item['id']}/"

    title = f"Sostituzione Batteria e Ricambi {v_name} - Procedura Sicura {today_str}"
    desc = f"Guida passo-passo per sostituire la batteria ({din_s}) e le spazzole tergicristallo su {v_name} senza errori alla centralina."
    schema_ctx = "https" + "://schema.org"
    schemas = json.dumps({"@context": schema_ctx, "@graph": [{"@type": "HowTo", "name": title, "description": desc, "step": [{"@type": "HowToStep", "name": s["name"], "text": s["text"]} for s in steps]}, {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Catalogo", "item": f"{DOMINIO_SITO}/"}, {"@type": "ListItem", "position": 2, "name": v_name, "item": f"{DOMINIO_SITO}/modello/{item['id']}/"}, {"@type": "ListItem", "position": 3, "name": "Guida", "item": canonical_url}]}]}, ensure_ascii=False)
    steps_html = "".join([f'<div class="tile-soft" style="display:flex;gap:0.9rem;margin-bottom:0.85rem"><div class="logo-icon font-mono" style="width:2.1rem;height:2.1rem;font-size:0.78rem;font-weight:800;flex-shrink:0">0{i}</div><div><h3 style="font-size:0.95rem;font-weight:800">{html.escape(s["name"])}</h3><p style="font-size:0.85rem;color:var(--muted);margin-top:0.3rem;line-height:1.6">{html.escape(s["text"])}</p></div></div>' for i, s in enumerate(steps, 1)])
    sidebar_html = get_buy_sidebar(item, amz_bat, amz_bat_top, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title, canonical_url, suffix="guide", awin_bat=awin_bat, awin_sec=awin_sec, awin_ter=awin_ter, awin_vin=awin_vin)

    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(desc), canonical_url, f'<script type="application/ld+json">{schemas}</script>')}</head><body>{get_navbar(today_str)}
    <section class="sub-hero"><div class="shell"><nav style="font-size:0.75rem;color:var(--muted);margin-bottom:0.65rem"><a href="/">Catalogo</a> / <a href="/marca/{brand_slug}/">{html.escape(item['marca'])}</a> / <a href="/modello/{item['id']}/">{html.escape(v_name)}</a> / <strong style="color:var(--text)">Guida Montaggio</strong></nav><span class="tag tag-cobalt">PROCEDURA OFFICINA</span><h1 class="font-display" style="font-size:1.85rem;font-weight:800;margin-top:0.6rem">Sostituzione Batteria e Manutenzione {html.escape(v_name)}</h1><p style="color:var(--muted);font-size:0.9rem;margin-top:0.4rem">{html.escape(item['sintomo_guasto_ai'])} Batteria di riferimento: <strong class="font-mono" style="color:var(--cobalt)">{html.escape(din_s)}</strong>.</p>{get_vehicle_nav_tabs(item, "guida")}</div></section>
    <main class="shell" style="padding-top:1.75rem;padding-bottom:2rem">
        <div class="dash-grid">
            <div>
                <div class="panel" style="padding:1.5rem;margin-bottom:1.5rem">
                    <h2 class="font-display" style="font-size:1.2rem;font-weight:800;margin-bottom:1rem">Procedura Passo-Passo</h2>
                    {steps_html}
                    <div class="tile-alert" style="margin-top:1rem"><strong style="font-size:0.8rem;color:#991b1b;display:block;margin-bottom:0.25rem">Avvertenza Tecnica</strong><p style="font-size:0.82rem;color:#7f1d1d">{html.escape(item['avviso_compatibilita'])}</p></div>
                </div>
                <div class="panel" style="padding:1.4rem"><h3 style="font-size:0.95rem;font-weight:800;margin-bottom:0.4rem">Note del Tecnico</h3><p style="font-size:0.86rem;color:var(--muted);line-height:1.65">{html.escape(item['nota_tecnica_ai'])}</p></div>
            </div>
            <aside class="sticky-side">{sidebar_html}</aside>
        </div>
        <div class="no-print" style="margin-top:2rem"><div class="cols-4">{get_related_grid(item, db)}</div></div>
    </main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>"""


def generate_diagnosis_page(item, db, brands_list, din_list, tires_list, today_str):
    amz_bat, amz_bat_top, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title, awin_bat, awin_sec, awin_ter, awin_vin = build_affiliate_links(item, suffix="diagnosi")
    brand_slug = brand_key(item)
    v_name = format_vehicle_name(item)
    din_s = extract_din_short(item["codice_batteria_din"])
    canonical_url = f"{DOMINIO_SITO}/diagnosi/errori-{item['id']}/"
    title = f"Problemi Batteria, Start&Stop e Ricambi {v_name}: Diagnosi ({today_str})"
    desc = f"Tabella diagnosi rapida per problemi di avviamento, Start&Stop non disponibile e ricambi ({din_s}) su {v_name}."
    rows = "".join([f'<tr><td data-lbl="Sintomo" style="font-weight:700;color:#991b1b;background:#fef2f2">{html.escape(e)}</td><td data-lbl="Causa" style="color:var(--muted)">{html.escape(c)}</td><td data-lbl="Soluzione" style="font-weight:700;color:#166534">{html.escape(f)}</td></tr>' for e, c, f in get_diagnostic_rows(item)])
    sidebar_html = get_buy_sidebar(item, amz_bat, amz_bat_top, eby_bat, amz_sec, eby_sec, sec_title, amz_ter, ter_title, amz_acc, acc_title, canonical_url, suffix="diag", awin_bat=awin_bat, awin_sec=awin_sec, awin_ter=awin_ter, awin_vin=awin_vin)

    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(desc), canonical_url, '<meta name="robots" content="noindex, follow">')}</head><body>{get_navbar(today_str)}
    <section class="sub-hero"><div class="shell"><nav style="font-size:0.75rem;color:var(--muted);margin-bottom:0.65rem"><a href="/">Catalogo</a> / <a href="/marca/{brand_slug}/">{html.escape(item['marca'])}</a> / <a href="/modello/{item['id']}/">{html.escape(v_name)}</a> / <strong style="color:var(--text)">Diagnosi</strong></nav><span class="tag-red" style="padding:3px 9px;border-radius:999px;font-size:11px;font-weight:800">DIAGNOSI VEICOLO</span><h1 class="font-display" style="font-size:1.85rem;font-weight:800;margin-top:0.6rem">Diagnosi Batteria, Start&amp;Stop e Usura {html.escape(v_name)}</h1><p style="color:var(--muted);font-size:0.9rem;margin-top:0.4rem">Identifica la causa dell'anomalia su {html.escape(v_name)} e verifica il ricambio <strong class="font-mono" style="color:var(--cobalt)">{html.escape(din_s)}</strong>.</p>{get_vehicle_nav_tabs(item, "diagnosi")}</div></section>
    <main class="shell" style="padding-top:1.75rem;padding-bottom:2rem">
        <div class="dash-grid">
            <div>
                <div class="data-box"><div class="data-hdr"><strong style="font-size:0.78rem;text-transform:uppercase">Tabella Sintomi e Interventi Risolutivi</strong></div><table class="data-tbl mob-stack"><thead><tr><th>Sintomo / Avviso Cruscotto</th><th>Causa Tecnica</th><th>Ricambio Consigliato</th></tr></thead><tbody>{rows}</tbody></table></div>
                <div class="tile-alert" style="margin-bottom:1.25rem"><strong style="font-size:0.8rem;color:#991b1b;display:block;margin-bottom:0.25rem">Attenzione Compatibilità</strong><p style="font-size:0.83rem;color:#7f1d1d">{html.escape(item['avviso_compatibilita'])}</p></div>
            </div>
            <aside class="sticky-side">{sidebar_html}</aside>
        </div>
        <div class="no-print" style="margin-top:2rem"><div class="cols-4">{get_related_grid(item, db)}</div></div>
    </main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>"""


def generate_brand_page(brand_info, brand_items, brands_list, din_list, tires_list, today_str):
    brand_name, brand_slug = brand_info["name"], brand_info["slug"]
    canonical_url = f"{DOMINIO_SITO}/marca/{brand_slug}/"
    title = f"Batterie, Tergicristalli e Catene {brand_name}: Tabella Modelli ({today_str})"
    desc = f"Archivio compatibilità per i {len(brand_items)} modelli {brand_name}: batterie EFB/AGM, misure spazzole tergicristallo e pneumatici."
    schema_ctx = "https" + "://schema.org"
    bc_schema = json.dumps({"@context": schema_ctx, "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Catalogo", "item": f"{DOMINIO_SITO}/"}, {"@type": "ListItem", "position": 2, "name": brand_name, "item": canonical_url}]}, ensure_ascii=False)
    table_rows = ""
    for it in brand_items:
        v_name = format_vehicle_name(it)
        table_rows += f'<tr><td data-lbl="Modello" style="font-weight:700"><a href="/modello/{it["id"]}/" style="color:var(--cobalt)">{html.escape(v_name)}</a></td><td data-lbl="Batteria" class="font-mono" style="font-weight:700">{html.escape(extract_din_short(it["codice_batteria_din"]))}</td><td data-lbl="Misure" class="font-mono">{html.escape(it["dimensioni_batteria_mm"])}</td><td data-lbl="Gomme">{html.escape(it["misure_pneumatici"])}</td><td style="text-align:right"><a href="/modello/{it["id"]}/" class="pill-btn">Scheda &rarr;</a></td></tr>'
    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(desc), canonical_url, f'<script type="application/ld+json">{bc_schema}</script>')}</head><body>{get_navbar(today_str)}
    <section class="sub-hero"><div class="shell"><nav style="font-size:0.75rem;color:var(--muted);margin-bottom:0.5rem"><a href="/">Catalogo</a> / <strong style="color:var(--cobalt)">{html.escape(brand_name)}</strong></nav><h1 class="font-display" style="font-size:2rem;font-weight:800">Batterie e Ricambi {html.escape(brand_name)} per Modello</h1><p style="color:var(--muted);font-size:0.9rem;margin-top:0.4rem">Tabella tecnica comparativa dei {len(brand_items)} modelli {html.escape(brand_name)} verificati.</p></div></section>
    <main class="shell" style="padding-top:1.75rem"><div class="data-box"><div class="data-hdr"><strong style="font-size:0.78rem;text-transform:uppercase">Modelli {html.escape(brand_name)} ({len(brand_items)})</strong></div><table class="data-tbl mob-stack"><thead><tr><th>Modello</th><th>Batteria DIN</th><th>Misure &amp; Polo</th><th>Pneumatici</th><th></th></tr></thead><tbody>{table_rows}</tbody></table></div></main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>"""


def generate_tire_hub_page(tire_entry, brands_list, din_list, tires_list, today_str):
    t_lbl, t_slug, items = tire_entry["label"], tire_entry["slug"], tire_entry["items"]
    canonical_url = f"{DOMINIO_SITO}/gomme/{t_slug}/"
    title = f"Catene da Neve e Calze Omologate {t_lbl}: Auto Compatibili e Spessore 7/9 mm ({today_str})"
    desc = f"Guida alle catene da neve 7 mm, 9 mm e calze omologate EN 16662-1 per pneumatici {t_lbl}. Elenco dei {len(items)} veicoli compatibili."
    schema_ctx = "https" + "://schema.org"
    bc_schema = json.dumps({"@context": schema_ctx, "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Catalogo", "item": f"{DOMINIO_SITO}/"}, {"@type": "ListItem", "position": 2, "name": "Catene & Calze Neve", "item": f"{DOMINIO_SITO}/problema/catene-da-neve-auto-non-catenabili/"}, {"@type": "ListItem", "position": 3, "name": t_lbl, "item": canonical_url}]}, ensure_ascii=False)
    amz_s = "https" + "://www.amazon.it/s?k="
    q_7mm = qp(f"catene da neve 7mm konig {t_lbl} omologate")
    q_calze = qp(f"calze da neve omologate EN 16662-1 {t_lbl}")
    amz_7 = f"{amz_s}{q_7mm}&tag={AMAZON_TAG}"
    amz_c = f"{amz_s}{q_calze}&tag={AMAZON_TAG}"
    rows = "".join([f'<tr><td data-lbl="Veicolo" style="font-weight:700"><a href="/modello/{it["id"]}/" style="color:var(--cobalt)">{html.escape(format_vehicle_name(it))}</a></td><td data-lbl="Segmento">{html.escape(it["categoria"])}</td><td data-lbl="Nota">{html.escape(it["avviso_compatibilita"][:95])}...</td><td style="text-align:right"><a href="/modello/{it["id"]}/" class="pill-btn">Scheda &rarr;</a></td></tr>' for it in items])
    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(desc), canonical_url, f'<script type="application/ld+json">{bc_schema}</script>')}</head><body>{get_navbar(today_str)}
    <main class="shell-narrow" style="padding-top:1.75rem"><div class="panel panel-accent"><div class="panel-hdr"><span class="tag tag-cobalt">MATRICE PNEUMATICI</span><h1 class="font-display" style="font-size:1.85rem;font-weight:800;margin-top:0.6rem">Catene da Neve e Calze Omologate Misura <span class="font-mono" style="color:var(--cobalt)">{html.escape(t_lbl)}</span></h1><p style="color:var(--muted);font-size:0.9rem;margin-top:0.4rem">Sulle vetture con cerchi in lega non catenabili occorrono catene slim da 7 mm oppure calze da neve omologate EN 16662-1.</p></div>
    <div class="panel-cnt"><div class="cols-2" style="margin-bottom:1.5rem"><a href="{amz_7}" target="_blank" rel="nofollow sponsored noopener" class="cta-amz">Catene Slim 7 mm ({html.escape(t_lbl)}) su Amazon &rarr;</a><a href="{amz_c}" target="_blank" rel="nofollow sponsored noopener" class="cta-eby">Calze Omologate EN 16662-1 su Amazon &rarr;</a></div>
    <div class="data-box" style="margin-bottom:0"><div class="data-hdr"><strong style="font-size:0.78rem;text-transform:uppercase">Veicoli con Pneumatici {html.escape(t_lbl)} ({len(items)})</strong></div><table class="data-tbl mob-stack"><thead><tr><th>Veicolo</th><th>Segmento</th><th>Nota Tecnica</th><th></th></tr></thead><tbody>{rows}</tbody></table></div></div></div></main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>"""


def generate_din_hub_page(din_entry, brands_list, din_list, tires_list, today_str):
    d_lbl, d_slug, items = din_entry["label"], din_entry["slug"], din_entry["items"]
    rep = items[0]
    canonical_url = f"{DOMINIO_SITO}/batteria/{d_slug}/"
    title = f"Batteria Auto/Moto Formato {d_lbl}: Dimensioni, Polarità e Veicoli Compatibili ({today_str})"
    desc = f"Specifiche tecniche formato batteria {d_lbl} ({rep['dimensioni_batteria_mm']}) ed elenco dei {len(items)} veicoli compatibili."
    schema_ctx = "https" + "://schema.org"
    bc_schema = json.dumps({"@context": schema_ctx, "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Catalogo", "item": f"{DOMINIO_SITO}/"}, {"@type": "ListItem", "position": 2, "name": "Batterie EFB & AGM", "item": f"{DOMINIO_SITO}/problema/batteria-scarica-start-stop/"}, {"@type": "ListItem", "position": 3, "name": d_lbl, "item": canonical_url}]}, ensure_ascii=False)
    amz_s = "https" + "://www.amazon.it/s?k="
    eby_s = "https" + "://www.ebay.it/sch/i.html?_nkw="
    q_din = qp(f"batteria varta bosch {d_lbl} EFB AGM")
    amz_u = f"{amz_s}{q_din}&tag={AMAZON_TAG}"
    eby_u = f"{eby_s}{q_din}&mkcid=1&mkrid=724-53478-19255-0&siteid=101&campid={EBAY_CAMPID}&customid=din-{d_slug}&toolid=10001&mkevt=1"
    rows = "".join([f'<tr><td data-lbl="Veicolo" style="font-weight:700"><a href="/modello/{it["id"]}/" style="color:var(--cobalt)">{html.escape(format_vehicle_name(it))}</a></td><td data-lbl="OEM" class="font-mono">{html.escape(it["codice_oem"])}</td><td data-lbl="Vano" class="font-mono">{html.escape(it["dimensioni_batteria_mm"])}</td><td style="text-align:right"><a href="/modello/{it["id"]}/" class="pill-btn">Scheda &rarr;</a></td></tr>' for it in items])
    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(desc), canonical_url, f'<script type="application/ld+json">{bc_schema}</script>')}</head><body>{get_navbar(today_str)}
    <main class="shell-narrow" style="padding-top:1.75rem"><div class="panel panel-accent"><div class="panel-hdr"><span class="tag tag-cobalt">FORMATO STANDARD DIN</span><h1 class="font-display" style="font-size:1.85rem;font-weight:800;margin-top:0.6rem">Batteria Formato <span class="font-mono" style="color:var(--cobalt)">{html.escape(d_lbl)}</span></h1><p style="color:var(--muted);font-size:0.9rem;margin-top:0.4rem">Ingombro vano: <strong>{html.escape(rep['dimensioni_batteria_mm'])}</strong> &middot; Compatibile con {len(items)} veicoli verificati.</p></div>
    <div class="panel-cnt"><div class="cols-2" style="margin-bottom:1.5rem"><a href="{amz_u}" target="_blank" rel="nofollow sponsored noopener" class="cta-amz">Cerca Batteria {html.escape(d_lbl)} su Amazon.it &rarr;</a><a href="{eby_u}" target="_blank" rel="nofollow sponsored noopener" class="cta-eby">Confronta su eBay.it &rarr;</a></div>
    <div class="data-box" style="margin-bottom:0"><div class="data-hdr"><strong style="font-size:0.78rem;text-transform:uppercase">Veicoli Compatibili ({len(items)})</strong></div><table class="data-tbl mob-stack"><thead><tr><th>Veicolo</th><th>Codice OEM</th><th>Misure Vano</th><th></th></tr></thead><tbody>{rows}</tbody></table></div></div></div></main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>"""


def generate_category_page(cat_slug, cat_meta, cat_items, brands_list, din_list, tires_list, today_str):
    canonical_url = f"{DOMINIO_SITO}/categoria/{cat_slug}/"
    title = f"{cat_meta['name']} - Archivio Tecnico {today_str}"
    schema_ctx = "https" + "://schema.org"
    bc_schema = json.dumps({"@context": schema_ctx, "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Catalogo", "item": f"{DOMINIO_SITO}/"}, {"@type": "ListItem", "position": 2, "name": cat_meta["short"], "item": canonical_url}]}, ensure_ascii=False)
    cards = "".join([render_vehicle_card(it, "default") for it in cat_items])
    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(cat_meta['desc']), canonical_url, f'<script type="application/ld+json">{bc_schema}</script>')}</head><body>{get_navbar(today_str)}
    <section class="sub-hero"><div class="shell"><nav style="font-size:0.75rem;color:var(--muted);margin-bottom:0.5rem"><a href="/">Catalogo</a> / <strong style="color:var(--cobalt)">{cat_meta['short']}</strong></nav><h1 class="font-display" style="font-size:2rem;font-weight:800">{cat_meta['name']}</h1><p style="color:var(--muted);font-size:0.9rem;margin-top:0.4rem">{cat_meta['desc']} ({len(cat_items)} veicoli).</p></div></section>
    <main class="shell" style="padding-top:1.75rem"><div class="cols-3">{cards}</div></main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>"""


def generate_problem_hub_page(prob_slug, prob_meta, db, brands_list, din_list, tires_list, today_str):
    canonical_url = f"{DOMINIO_SITO}/problema/{prob_slug}/"
    title = f"{prob_meta['title']} ({today_str}) - {NOME_PORTALE}"
    schema_ctx = "https" + "://schema.org"
    bc_schema = json.dumps({"@context": schema_ctx, "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Catalogo", "item": f"{DOMINIO_SITO}/"}, {"@type": "ListItem", "position": 2, "name": prob_meta["short"], "item": canonical_url}]}, ensure_ascii=False)
    rows = "".join([f'<tr><td data-lbl="Veicolo" style="font-weight:700"><a href="/modello/{it["id"]}/" style="color:var(--cobalt)">{html.escape(format_vehicle_name(it))}</a></td><td data-lbl="Batteria" class="font-mono">{html.escape(extract_din_short(it["codice_batteria_din"]))}</td><td data-lbl="Gomme">{html.escape(it["misure_pneumatici"])}</td><td style="text-align:right"><a href="/modello/{it["id"]}/" class="pill-btn">Scheda &rarr;</a></td></tr>' for it in db[:80]])
    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(prob_meta['desc']), canonical_url, f'<script type="application/ld+json">{bc_schema}</script>')}</head><body>{get_navbar(today_str)}
    <section class="sub-hero"><div class="shell"><span class="tag-red" style="padding:3px 9px;border-radius:999px;font-size:11px;font-weight:800">GUIDA TECNICA</span><h1 class="font-display" style="font-size:1.95rem;font-weight:800;margin-top:0.6rem">{html.escape(prob_meta['title'])}</h1><p style="color:var(--muted);font-size:0.9rem;margin-top:0.45rem;max-width:50rem">{html.escape(prob_meta['desc'])}</p></div></section>
    <main class="shell" style="padding-top:1.75rem"><div class="data-box"><div class="data-hdr"><strong style="font-size:0.78rem;text-transform:uppercase">Veicoli Verificati ({len(db)})</strong></div><table class="data-tbl mob-stack"><thead><tr><th>Veicolo</th><th>Batteria</th><th>Pneumatici</th><th></th></tr></thead><tbody>{rows}</tbody></table></div></main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>"""


RICAMBI_HUBS = {
    "batterie": {"short": "Batterie", "h1": "Batterie Auto e Moto: Sigla DIN Corretta per Ogni Modello", "desc": "Hub batterie auto e moto: sigla DIN, capacità e misure vano per ogni modello verificato, con confronto prezzi su Amazon, eBay e partner.", "intro": "Per ogni veicolo trovi la sigla DIN corretta (L1, L2, L3, EFB, AGM) e il confronto prezzi sugli store. Le auto con Start&Stop richiedono una batteria EFB o AGM.", "part": "batteria", "generic": "batteria auto 12v", "moto_ok": True},
    "filtri": {"short": "Filtri", "h1": "Filtri Auto e Moto: Olio, Aria e Abitacolo per Modello", "desc": "Hub filtri olio, aria e abitacolo per i modelli verificati: link diretti agli store con ricerca mirata Marca Modello.", "intro": "Filtro olio, aria motore e abitacolo sono i ricambi del tagliando. Scegli il veicolo e apri la ricerca già mirata sullo store.", "part": "filtri tagliando", "generic": "kit filtri tagliando auto", "moto_ok": True},
    "tergicristalli": {"short": "Tergicristalli", "h1": "Spazzole Tergicristallo: Misure e Attacchi per Modello", "desc": "Hub spazzole tergicristallo: misure lato guida e passeggero e attacco per ogni auto verificata, con confronto prezzi.", "intro": "Misure lato guida e passeggero e tipo di attacco per ogni auto. Le moto e gli scooter non sono inclusi.", "part": "spazzole tergicristallo", "generic": "spazzole tergicristallo bosch aerotwin", "moto_ok": False},
    "freni": {"short": "Freni", "h1": "Pastiglie e Dischi Freno: Ricambi per Modello", "desc": "Hub freni: pastiglie e dischi per i modelli verificati, con ricerca mirata Marca Modello sugli store partner.", "intro": "Pastiglie e dischi vanno sempre sostituiti per asse. Apri la ricerca mirata per il tuo modello e verifica il codice sul libretto.", "part": "pastiglie freno", "generic": "pastiglie freno auto", "moto_ok": True},
}


def generate_ricambi_hub_page(slug, meta, db, brands_list, din_list, tires_list, today_str):
    canonical_url = f"{DOMINIO_SITO}/ricambi/{slug}/"
    title = f"{meta['h1']} ({verified_label()})"
    schema_ctx = "https" + "://schema.org"
    bc_schema = json.dumps({"@context": schema_ctx, "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Catalogo", "item": f"{DOMINIO_SITO}/"}, {"@type": "ListItem", "position": 2, "name": meta["short"], "item": canonical_url}]}, ensure_ascii=False)
    rows = ""
    for it in db:
        if is_moto_or_scooter(it) and not meta["moto_ok"]:
            continue
        v_name = format_vehicle_name(it)
        q = f"{v_name} {meta['part']}"
        amz = clean_aff_url(amazon_search_url(q)) if AMAZON_ENABLED else ""
        eby = clean_aff_url(ebay_search_url(q, f"{it['id']}-hub-{slug}")) if EBAY_ENABLED else ""
        spec = {"batterie": it["codice_batteria_din"], "tergicristalli": it["spazzole_tergicristallo"]}.get(slug, it["categoria"])
        btns = (_aff_btn(amz, "cta-amz", "Amazon") if amz else "") + (_aff_btn(eby, "cta-eby", "eBay") if eby else "")
        rows += f'<tr><td data-lbl="Veicolo" style="font-weight:700"><a href="/modello/{it["id"]}/" style="color:var(--cobalt)">{html.escape(v_name)}</a></td><td data-lbl="Dato">{html.escape(spec)}</td><td style="text-align:right"><div style="display:flex;gap:0.4rem;justify-content:flex-end;flex-wrap:wrap">{btns}</div></td></tr>'
    others = " &middot; ".join(f'<a href="/ricambi/{s}/">{m["short"]}</a>' for s, m in RICAMBI_HUBS.items() if s != slug)
    g_amz = clean_aff_url(amazon_search_url(meta["generic"])) if AMAZON_ENABLED else ""
    g_eby = clean_aff_url(ebay_search_url(meta["generic"], f"hub-{slug}")) if EBAY_ENABLED else ""
    g_btns = (_aff_btn(g_amz, "cta-amz", "Cerca su Amazon") if g_amz else "") + (_aff_btn(g_eby, "cta-eby", "Cerca su eBay") if g_eby else "")
    return f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(html.escape(title), html.escape(meta['desc']), canonical_url, f'<script type="application/ld+json">{bc_schema}</script>')}</head><body>{get_navbar(today_str)}
    <section class="sub-hero"><div class="shell"><nav style="font-size:0.75rem;color:var(--muted);margin-bottom:0.5rem"><a href="/">Catalogo</a> / <strong style="color:var(--cobalt)">{meta['short']}</strong></nav><h1 class="font-display" style="font-size:2rem;font-weight:800">{html.escape(meta['h1'])}</h1><p style="color:var(--muted);font-size:0.9rem;margin-top:0.4rem;max-width:52rem">{html.escape(meta['intro'])}</p><p style="font-size:0.75rem;color:var(--muted);margin-top:0.4rem">Verificato {verified_label()}</p></div></section>
    <main class="shell" style="padding-top:1.75rem;padding-bottom:2rem"><div style="display:flex;gap:0.5rem;flex-wrap:wrap;margin-bottom:1.25rem">{g_btns}</div>
    <div class="data-box"><div class="data-hdr"><strong style="font-size:0.78rem;text-transform:uppercase">{meta['short']} per modello</strong></div><table class="data-tbl mob-stack"><thead><tr><th>Veicolo</th><th>Dato tecnico</th><th></th></tr></thead><tbody>{rows}</tbody></table></div>
    <p class="aff-note">{AFFILIATE_DISCLAIMER}</p><p style="font-size:0.82rem;margin-top:1rem"><strong>Altri ricambi:</strong> {others}</p></main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>"""


def _write_marca_index_page(brands_list, site_domain, site_name, unit_label, disclaimer_text=""):
    import html as _h
    sorted_brands = sorted(brands_list, key=lambda b: b["name"].lower())
    cards = "".join(
        f'<a href="/marca/{_h.escape(b["slug"], quote=True)}/" '
        'style="display:flex;justify-content:space-between;align-items:center;padding:14px 16px;'
        'background:#1e293b;border:1px solid #334155;border-radius:10px;color:#f8fafc;'
        'text-decoration:none;font-weight:600;gap:10px;">'
        f'<span>{_h.escape(b["name"])}</span>'
        '<span style="font-size:12px;color:#cbd5e1;background:#0f172a;padding:3px 8px;'
        f'border-radius:999px;white-space:nowrap;">{b["count"]} {unit_label}</span></a>'
        for b in sorted_brands
    )
    disc_block = (
        '<footer style="max-width:1120px;margin:0 auto;padding:18px 18px 36px;'
        'border-top:1px solid #334155;font-size:12px;color:#94a3b8;line-height:1.6;">'
        f'<p style="margin:0;">{_h.escape(disclaimer_text)}</p></footer>'
        if disclaimer_text else ""
    )
    page_title = f"Tutte le Marche | {site_name}"
    page_desc = (
        f"Elenco completo delle {len(sorted_brands)} marche disponibili su {site_name} "
        "con accesso diretto a guide, codici e ricambi compatibili."
    )
    canonical = f"{site_domain}/marca/"
    doc = (
        '<!DOCTYPE html><html lang="it"><head>'
        '<meta charset="UTF-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">'
        f'<title>{_h.escape(page_title)}</title>'
        f'<meta name="description" content="{_h.escape(page_desc, quote=True)}">'
        f'<link rel="canonical" href="{_h.escape(canonical, quote=True)}">'
        '</head><body style="margin:0;background:#0f172a;color:#f8fafc;'
        'font-family:system-ui,-apple-system,sans-serif;line-height:1.5;">'
        '<main style="max-width:1120px;margin:0 auto;padding:28px 18px 32px;">'
        '<nav style="font-size:13px;color:#94a3b8;margin-bottom:14px;">'
        '<a href="/" style="color:#fb923c;text-decoration:none;">Catalogo</a> / Marche</nav>'
        '<h1 style="margin:0 0 8px;font-size:28px;">Tutte le marche</h1>'
        f'<p style="margin:0 0 22px;color:#cbd5e1;font-size:15px;">{_h.escape(page_desc)}</p>'
        f'<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px;">{cards}</div>'
        f'</main>{disc_block}</body></html>'
    )
    write_dir_html("marca", doc)


def _ensure_marca_in_sitemap(site_domain, out_dir):
    import os as _os
    sm = _os.path.join(out_dir, "sitemap.xml")
    if not _os.path.isfile(sm):
        return
    txt = open(sm, encoding="utf-8").read()
    loc = f"{site_domain}/marca/"
    if "<urlset" in txt and f"<loc>{loc}</loc>" not in txt and "</urlset>" in txt:
        txt = txt.replace("</urlset>", f"<url><loc>{loc}</loc></url>\n</urlset>", 1)
        with open(sm, "w", encoding="utf-8") as f:
            f.write(txt)


def generate_static_pages(brands_map, brands_list, din_list, tires_list, total_models, today_str):
    for folder, fname, content in [
        ("metodo-di-verifica", "index.html", f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(f"Protocollo di Verifica Tecnica - {NOME_PORTALE}", "Come verifichiamo sigle DIN, polarità, attacchi tergicristallo e misure pneumatici.", f"{DOMINIO_SITO}/metodo-di-verifica/")}</head><body>{get_navbar(today_str)}<main class="shell-narrow" style="padding-top:2rem"><div class="panel panel-accent panel-cnt" style="font-size:0.9rem;color:var(--muted);line-height:1.7"><h1 class="font-display" style="font-size:1.9rem;color:var(--text);margin-bottom:0.6rem">Protocollo di Verifica Tecnica {NOME_PORTALE}</h1><p style="margin-bottom:1rem">Archivio attivo: <strong>{total_models} veicoli verificati</strong> (aggiornato al {today_str}). Ogni scheda incrocia norme dimensionali europee DIN/EN, posizione dei poli, tecnologie EFB/AGM per Start&amp;Stop e ingombri passaruota.</p><p style="margin-bottom:1rem">Le dimensioni dei vani batteria sono espresse in millimetri (Lunghezza &times; Larghezza &times; Altezza) e confrontate con i codici di primo impianto OEM dei costruttori europei e asiatici.</p><div class="tile-green"><strong style="color:#166534">Segnalazioni tecniche:</strong> <a href="mailto:{CONTACT_EMAIL}" class="font-mono" style="text-decoration:underline">{CONTACT_EMAIL}</a></div></div></main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>"""),
        ("privacy-e-note-legali", "index.html", f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(f"Privacy Policy e Note Legali - {NOME_PORTALE}", "Informativa privacy, uso descrittivo marchi e trasparenza affiliazione.", f"{DOMINIO_SITO}/privacy-e-note-legali/")}</head><body>{get_navbar(today_str)}<main class="shell-narrow" style="padding-top:2rem"><div class="panel panel-accent panel-cnt" style="font-size:0.9rem;color:var(--muted);line-height:1.7"><h1 class="font-display" style="font-size:1.9rem;color:var(--text);margin-bottom:0.75rem">Privacy Policy e Note Legali</h1><div class="tile-warn" style="margin-bottom:1rem"><strong style="color:#92400e">{AFFILIATE_DISCLAIMER}</strong></div><p style="margin-bottom:0.75rem">I marchi automobilistici e motociclistici citati appartengono ai rispettivi proprietari e sono utilizzati esclusivamente a scopo descrittivo per identificare la compatibilità dei ricambi ai sensi dell'Art. 21 del Codice della Proprietà Industriale.</p><p style="margin-bottom:0.75rem"><strong>Cookie e Tracciamento:</strong> il portale è generato in modo statico e non installa cookie di profilazione proprietari. Cliccando sui pulsanti verso gli store partner (Amazon, eBay, Awin), i rispettivi siti possono impostare cookie tecnici di attribuzione affiliazione secondo le loro informative.</p><p>Per richieste o segnalazioni: <a href="mailto:{CONTACT_EMAIL}" class="font-mono" style="text-decoration:underline">{CONTACT_EMAIL}</a></p></div><div style="max-width:72ch;margin:1.25rem auto 0;padding:1rem 1.25rem;border:1px solid rgba(148,163,184,0.28);border-radius:10px;font-size:0.92rem;line-height:1.6;"><strong>Titolare e Gestore del sito:</strong> Simone Scicchitani (progetto editoriale indipendente; per contatti e richieste privacy fare riferimento all&rsquo;indirizzo email indicato in questa pagina).<br><strong>Hosting e dati tecnici:</strong> il sito &egrave; statico, non utilizza script di tracciamento di terze parti n&eacute; cookie di profilazione ed &egrave; erogato tramite Cloudflare Pages (i log tecnici di accesso, come indirizzo IP e user-agent, sono trattati da Cloudflare secondo la relativa informativa privacy).</div></main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>"""),
        ("", "404.html", f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(f"Pagina Non Trovata (404) - {NOME_PORTALE}", "Cerca il veicolo nel catalogo aggiornato.", f"{DOMINIO_SITO}/404.html", '<meta name="robots" content="noindex">')}</head><body>{get_navbar(today_str)}<main class="shell-narrow" style="padding-top:2.5rem"><div class="panel panel-danger panel-cnt" style="text-align:center"><span class="tag-red" style="padding:3px 9px;border-radius:999px;font-size:11px;font-weight:800">ERRORE 404</span><h1 class="font-display" style="font-size:1.85rem;margin:0.75rem 0 0.4rem">Scheda Veicolo Non Trovata</h1><p style="color:var(--muted);font-size:0.9rem;margin-bottom:1.25rem">Torna all'indice generale per cercare marca, modello o misura pneumatico.</p><a href="/" class="cta-orange" style="display:inline-flex">Torna alla Homepage &rarr;</a></div></main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>""")
    ]:
        out_dir = os.path.join(OUTPUT_DIR, folder) if folder else OUTPUT_DIR
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, fname), "w", encoding="utf-8") as f:
            f.write(content)

    sections = ""
    for b in brands_list:
        lis = ""
        for it in brands_map[b["slug"]]["items"]:
            extra_links = "" if is_moto_or_scooter(it) else f'<a href="/tergicristalli/{it["id"]}/" style="color:var(--cobalt);margin-right:0.75rem">Tergi</a><a href="/catene-neve/{it["id"]}/" style="color:var(--emerald);margin-right:0.75rem">Catene</a>'
            lis += f'<li style="padding:0.5rem 0;border-bottom:1px solid var(--border);display:flex;flex-wrap:wrap;justify-content:space-between;gap:0.5rem;font-size:0.82rem"><a href="/modello/{it["id"]}/" style="font-weight:700">{html.escape(format_vehicle_name(it))} <span class="font-mono" style="color:var(--cobalt)">({html.escape(extract_din_short(it["codice_batteria_din"]))})</span></a><span>{extra_links}<a href="/diagnosi/errori-{it["id"]}/" style="color:var(--crimson);margin-right:0.75rem">Diagnosi</a><a href="/guida/sostituzione-{it["id"]}/" style="color:var(--text);font-weight:600">Guida &rarr;</a></span></li>'
        sections += f'<div class="panel panel-cnt" style="margin-bottom:1rem"><div style="display:flex;justify-content:space-between;padding-bottom:0.65rem;border-bottom:1px solid var(--border);margin-bottom:0.45rem"><h2 class="font-display" style="font-size:1.1rem;font-weight:800"><a href="/marca/{b["slug"]}/">{html.escape(b["name"])}</a></h2><span class="tag">{b["count"]} veicoli</span></div><ul>{lis}</ul></div>'
    map_dir = os.path.join(OUTPUT_DIR, "mappa-completa")
    os.makedirs(map_dir, exist_ok=True)
    with open(os.path.join(map_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(f"""<!DOCTYPE html><html lang="it"><head>{get_head_assets(f"Mappa Completa Catalogo ({today_str}) - {NOME_PORTALE}", "Indice completo di auto, moto, batterie DIN e misure pneumatici.", f"{DOMINIO_SITO}/mappa-completa/")}</head><body>{get_navbar(today_str)}<section class="sub-hero"><div class="shell"><h1 class="font-display" style="font-size:2rem;font-weight:800">Indice Completo Veicoli, Batterie DIN e Misure Pneumatici</h1></div></section><main class="shell" style="padding-top:1.75rem">{sections}</main>{get_footer(brands_list, din_list, tires_list)}{COMMON_JS}</body></html>""")


def render_vehicle_card(item, mode="default"):
    cat_g = get_cat_group(item["categoria"])
    b_slug = brand_key(item)
    v_name = format_vehicle_name(item)
    din_s = extract_din_short(item["codice_batteria_din"])
    tergi_s = item["spazzole_tergicristallo"].split("(")[0].strip()
    search_blob = html.escape(f"{item['marca'].lower()} {v_name.lower()} {din_s.lower()} {item['codice_oem'].lower()} {item['misure_pneumatici'].lower()} {item['categoria'].lower()}")
    badge = '<span class="tag tag-green" style="font-size:10px">NUOVO</span>' if mode == "new" else f'<span class="font-mono" style="font-size:11px;font-weight:700;color:#16a34a">{html.escape(item["fascia_prezzo_batteria"])}</span>'
    cls = "v-card" if mode == "new" else "v-card model-card"
    return f"""<a href="/modello/{item["id"]}/" class="{cls}" data-cat="{cat_g}" data-brand="{b_slug}" data-search="{search_blob}">
        <div>
            <div style="display:flex;justify-content:space-between;align-items:center;gap:0.4rem;margin-bottom:0.55rem">
                <span class="tag" style="font-size:10px">{html.escape(item["marca"])}</span>
                {badge}
            </div>
            <h3 class="font-display" style="font-size:1.02rem;font-weight:800;line-height:1.28">{html.escape(v_name)}</h3>
            <p style="font-size:0.75rem;color:var(--muted);margin-top:0.2rem">{html.escape(item["categoria"])}</p>
        </div>
        <div style="margin-top:0.95rem;padding-top:0.75rem;border-top:1px solid var(--border);display:flex;flex-direction:column;gap:0.35rem;font-size:0.75rem">
            <div style="display:flex;justify-content:space-between;gap:0.5rem"><span style="color:var(--muted)">Batteria:</span><span class="font-mono" style="font-weight:700;color:var(--cobalt)">{html.escape(din_s)}</span></div>
            <div style="display:flex;justify-content:space-between;gap:0.5rem"><span style="color:var(--muted)">Tergi:</span><span style="font-weight:600;text-align:right">{html.escape(tergi_s)}</span></div>
            <div style="display:flex;justify-content:space-between;gap:0.5rem"><span style="color:var(--muted)">Gomme:</span><span class="font-mono" style="font-weight:600">{html.escape(item["misure_pneumatici"].split(",")[0].strip())}</span></div>
        </div>
    </a>"""



SEARCH_JS = r"""
const SEARCH_INDEX = __INDEX__;
function normQ(s) { return (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9\/.+ ]+/g, ' ').replace(/\s+/g, ' ').trim(); }
function matchQ(hay, q) { var h = normQ(hay), t = normQ(q).split(' '); for (var i = 0; i < t.length; i++) { if (t[i] && h.indexOf(t[i]) < 0) return false; } return true; }
function escQ(s) { return String(s).replace(/[&<>"]/g, function(c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
function instantSuggest() {
    var box = document.getElementById('sgBox'), inp = document.getElementById('searchInput');
    if (!box || !inp) return;
    if (normQ(inp.value).length < 2) { box.classList.add('hidden'); box.innerHTML = ''; return; }
    var out = [];
    for (var i = 0; i < SEARCH_INDEX.length && out.length < 8; i++) { if (matchQ(SEARCH_INDEX[i][5], inp.value)) out.push(SEARCH_INDEX[i]); }
    box.innerHTML = out.length ? out.map(function(r) { return '<a class="sg-item" href="/modello/' + r[0] + '/"><strong>' + escQ(r[1]) + '</strong><span class="sg-oem">' + escQ(r[2]) + '</span></a>'; }).join('') : '<div class="sg-empty">Nessun risultato: prova con marca, modello o codice OEM.</div>';
    box.classList.remove('hidden');
}
"""


def generate_index_page(db, brands_map, brands_list, din_list, tires_list, today_str):
    hot_items = [x for x in db if any(k in format_vehicle_name(x).lower() for k in BESTSELLER_KEYWORDS)][:10]
    hot_rows = "".join([
        f'<tr><td data-lbl="Veicolo" style="font-weight:700"><a href="/modello/{it["id"]}/" style="color:var(--text)">{html.escape(format_vehicle_name(it))}</a><span style="display:block;font-size:11px;color:var(--muted);font-weight:500">{html.escape(it["categoria"])}</span></td>'
        f'<td data-lbl="Batteria" class="font-mono" style="font-weight:700;color:var(--cobalt)">{html.escape(extract_din_short(it["codice_batteria_din"]))}</td>'
        f'<td data-lbl="Tergi">{html.escape(it["spazzole_tergicristallo"].split("(")[0].strip())}</td>'
        f'<td data-lbl="Gomme" class="font-mono">{html.escape(it["misure_pneumatici"])}</td>'
        f'<td style="text-align:right"><a href="/modello/{it["id"]}/" class="cta-orange" style="display:inline-flex;padding:0.42rem 0.75rem;font-size:0.75rem">Apri &rarr;</a></td></tr>'
        for it in hot_items
    ])
    recent_cards = "".join([render_vehicle_card(it, "new") for it in reversed(db[-3:])])
    all_cards = "".join([render_vehicle_card(it, "default") for it in db])
    sorted_brands = sorted(brands_list, key=lambda x: x["name"].lower())
    brand_opts = "".join([f'<option value="{b["slug"]}">{html.escape(b["name"])} ({b["count"]})</option>' for b in sorted_brands])
    brand_pills = "".join([f'<a href="/marca/{b["slug"]}/" class="pill-dark">{html.escape(b["name"])} ({b["count"]})</a>' for b in brands_list[:10]])
    tire_pills = "".join([f'<a href="/gomme/{t["slug"]}/" class="pill-dark font-mono">{html.escape(t["label"])}</a>' for t in tires_list[:7]])

    brand_models_data = {}
    for b in sorted_brands:
        b_sl = b["slug"]
        brand_models_data[b_sl] = [
            {"id": it["id"], "name": format_vehicle_name(it), "din": extract_din_short(it["codice_batteria_din"])}
            for it in sorted(brands_map[b_sl]["items"], key=lambda x: format_vehicle_name(x).lower())
        ]
    brand_models_json = json.dumps(brand_models_data, ensure_ascii=False).replace("</", "<\\/")
    search_index = [[it["id"], format_vehicle_name(it), it["codice_oem"], it["marca"], brand_key(it), f'{it["marca"]} {format_vehicle_name(it)} {it["codice_oem"]} {it["codice_batteria_din"]} {it["misure_pneumatici"]} {it["categoria"]}'] for it in db]
    search_js = SEARCH_JS.replace("__INDEX__", json.dumps(search_index, ensure_ascii=False).replace("</", "<\\/"))
    all_brand_links = "".join([f'<a href="/marca/{b["slug"]}/" class="brand-chip">{html.escape(b["name"])}<span>{b["count"]} modelli</span></a>' for b in sorted_brands])

    schema_ctx = "https" + "://schema.org"
    ws_schema = json.dumps({"@context": schema_ctx, "@type": "WebSite", "name": NOME_PORTALE, "url": f"{DOMINIO_SITO}/", "inLanguage": "it-IT"}, ensure_ascii=False)
    extra = f'<link rel="alternate" type="application/rss+xml" title="{NOME_PORTALE} RSS" href="{DOMINIO_SITO}/feed.xml"><script type="application/ld+json">{ws_schema}</script>'
    head = get_head_assets(f"Batterie Auto, Tergicristalli e Catene da Neve ({today_str}) - Verifica Compatibilità | {NOME_PORTALE}", "Archivio tecnico indipendente di batterie EFB/AGM, spazzole tergicristallo e catene da neve per auto, SUV e moto.", f"{DOMINIO_SITO}/", extra)

    return f"""<!DOCTYPE html><html lang="it"><head>{head}</head><body>{get_navbar(today_str)}
    <section class="cockpit-hero"><div class="shell">
        <div style="display:flex;flex-wrap:wrap;gap:0.5rem;margin-bottom:0.9rem">
            <span class="tag-orange" style="padding:3px 9px;border-radius:999px;font-size:11px;font-weight:800">CONFIGURATORE OEM AUTO &amp; MOTO</span>
            <span class="pill-dark font-mono" style="border-radius:999px">{len(db)} VEICOLI &middot; {len(din_list)} FORMATI DIN</span>
        </div>
        <h1 class="font-display" style="font-size:2.3rem;font-weight:800;max-width:48rem;line-height:1.12;letter-spacing:-0.03em">Seleziona la tua auto o moto e verifica subito i ricambi compatibili.</h1>
        <p style="color:#cbd5e1;font-size:0.96rem;margin-top:0.7rem;max-width:44rem">Codici DIN, dimensioni vano in millimetri, polo positivo, tecnologia EFB o AGM per Start&amp;Stop e catene slim 7 mm per cerchi non catenabili.</p>

        <div class="config-box">
            <div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.05em;color:#fdba74;margin-bottom:0.6rem">Ricerca Guidata per Veicolo (2 Clic)</div>
            <div class="config-grid">
                <select id="cfgBrand" onchange="updateCfgModels()" class="cfg-select">
                    <option value="">1. Scegli Marca ({len(sorted_brands)})...</option>
                    {brand_opts}
                </select>
                <select id="cfgModel" onchange="enableCfgGo()" class="cfg-select" disabled style="opacity:0.75">
                    <option value="">2. Scegli Modello...</option>
                </select>
                <button type="button" id="cfgGoBtn" onclick="goCfgVehicle()" class="cta-orange" style="padding:0.85rem 1.35rem;font-size:0.9rem;white-space:nowrap">Vedi Ricambi &rarr;</button>
            </div>
            <div style="margin-top:0.85rem;padding-top:0.85rem;border-top:1px solid rgba(255,255,255,0.12)">
                <input type="text" id="searchInput" oninput="filterModels();instantSuggest()" autocomplete="off" aria-label="Cerca modello, marca o codice OEM" placeholder="Oppure cerca direttamente per sigla batteria, codice OEM o misura gomma (es. L2 60Ah, 205/55 R16, YTZ8V, Golf 7)..." class="search-field"><div id="sgBox" class="sg-box hidden" role="listbox"></div>
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:0.4rem;margin-top:0.85rem;align-items:center"><span style="font-size:10px;font-weight:700;text-transform:uppercase;color:#94a3b8">Costruttori:</span>{brand_pills}</div>
            <div style="display:flex;flex-wrap:wrap;gap:0.4rem;margin-top:0.5rem;align-items:center"><span style="font-size:10px;font-weight:700;text-transform:uppercase;color:#94a3b8">Pneumatici:</span>{tire_pills}</div>
        </div>
    </div></section>

    <main class="shell" style="padding-top:1.75rem">
        <section style="margin-bottom:2.25rem">
            <div class="cols-4">
                <a href="/problema/batteria-scarica-start-stop/" class="cat-tile"><div class="cat-ico"><svg width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><rect x="3" y="6" width="18" height="13" rx="2"/><path d="M7 6V4h3v2M14 6V4h3v2M8 12h2M14 12h2M15 11v2"/></svg></div><div><strong style="font-size:0.88rem;display:block">Batterie EFB &amp; AGM</strong><span style="font-size:0.75rem;color:var(--muted)">Sigle DIN, Ah, spunto &amp; polo</span></div></a>
                <a href="/problema/spazzole-tergicristallo-misure-attacchi/" class="cat-tile"><div class="cat-ico" style="background:#eff6ff;color:var(--cobalt);border-color:#bfdbfe"><svg width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 16c4.5-4.5 13.5-4.5 18 0M12 16l5-9"/></svg></div><div><strong style="font-size:0.88rem;display:block">Spazzole Tergicristallo</strong><span style="font-size:0.75rem;color:var(--muted)">Lunghezze mm e attacchi</span></div></a>
                <a href="/problema/catene-da-neve-auto-non-catenabili/" class="cat-tile"><div class="cat-ico" style="background:#f0fdf4;color:var(--emerald);border-color:#bbf7d0"><svg width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/></svg></div><div><strong style="font-size:0.88rem;display:block">Catene 7 mm &amp; Calze</strong><span style="font-size:0.75rem;color:var(--muted)">Per misura gomma a libretto</span></div></a>
                <a href="/categoria/moto-e-scooter/" class="cat-tile"><div class="cat-ico" style="background:#f1f5f9;color:var(--text);border-color:#cbd5e1"><svg width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><circle cx="6" cy="16" r="3"/><circle cx="18" cy="16" r="3"/><path stroke-linecap="round" stroke-linejoin="round" d="M6 16l4-7h4l4 7M10 9l-2-3"/></svg></div><div><strong style="font-size:0.88rem;display:block">Moto &amp; Scooter</strong><span style="font-size:0.75rem;color:var(--muted)">Batterie sigillate YTZ / YTX</span></div></a>
            </div>
        </section>

        <section id="hubRicambi" style="margin-bottom:2.25rem">
            <h2 class="font-display" style="font-size:1.25rem;font-weight:800;margin-bottom:0.7rem">Ricambi per Categoria</h2>
            <div class="cols-4">{"".join(f'<a href="/ricambi/{s}/" class="cat-tile"><div><strong style="font-size:0.9rem;display:block">{m["short"]}</strong><span style="font-size:0.75rem;color:var(--muted)">Tutti i modelli &rarr;</span></div></a>' for s, m in RICAMBI_HUBS.items())}</div>
        </section>

        <section id="bestsellerSection" style="margin-bottom:2.25rem">
            <div style="display:flex;justify-content:space-between;align-items:flex-end;margin-bottom:0.85rem"><div><span class="font-mono" style="font-size:11px;font-weight:700;color:var(--orange-dark);text-transform:uppercase">Tabella Rapida Italia</span><h2 class="font-display" style="font-size:1.4rem;font-weight:800">Modelli Più Cercati a Colpo d'Occhio</h2></div><a href="#catalogoCompleto" style="font-size:0.78rem;font-weight:700;color:var(--cobalt)">Tutti i {len(db)} veicoli &darr;</a></div>
            <div class="data-box" style="margin-bottom:0"><table class="data-tbl mob-stack"><thead><tr><th>Veicolo</th><th>Batteria DIN</th><th>Spazzole Tergi</th><th>Pneumatici</th><th></th></tr></thead><tbody>{hot_rows}</tbody></table></div>
        </section>

        <section id="recentSection" style="margin-bottom:2.25rem">
            <div style="display:flex;justify-content:space-between;align-items:flex-end;margin-bottom:0.85rem"><div><span class="font-mono" style="font-size:11px;font-weight:700;color:var(--emerald);text-transform:uppercase">Ultime Aggiunte</span><h2 class="font-display" style="font-size:1.4rem;font-weight:800">Nuove Schede Verificate</h2></div><a href="/mappa-completa/" style="font-size:0.78rem;font-weight:700;color:var(--cobalt)">Indice A-Z &rarr;</a></div>
            <div class="cols-3">{recent_cards}</div>
        </section>

        <section id="tutteMarche" style="margin-bottom:2.25rem"><h2 class="font-display" style="font-size:1.4rem;font-weight:800;margin-bottom:0.85rem">Tutte le marche</h2><div class="brand-grid">{all_brand_links}</div></section>

        <section id="catalogoCompleto" style="padding-top:1.5rem;border-top:1px solid var(--border)">
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.75rem;margin-bottom:1rem">
                <div><h2 class="font-display" style="font-size:1.4rem;font-weight:800">Archivio Completo Veicoli</h2><p id="resultsCounter" class="font-mono" style="font-size:0.75rem;color:var(--muted)">Visualizzati: {len(db)} veicoli</p></div>
                <div><label for="brandSelect" style="font-size:0.78rem;font-weight:700;margin-right:0.35rem">Costruttore:</label><select id="brandSelect" onchange="filterModels()" style="font-size:0.78rem;font-weight:700;background:#fff;border:1px solid var(--border-strong);border-radius:0.375rem;padding:0.45rem 0.7rem"><option value="all">Tutte ({len(brands_list)})</option>{brand_opts}</select></div>
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:0.45rem;margin-bottom:1.25rem">
                <button type="button" onclick="setCategory('all',this)" class="cat-btn cta-carbon" style="padding:0.48rem 0.85rem;font-size:0.75rem">Tutti ({len(db)})</button>
                <button type="button" onclick="setCategory('utilitarie-e-citycar',this)" class="cat-btn pill-btn" style="padding:0.48rem 0.85rem">Utilitarie &amp; Citycar</button>
                <button type="button" onclick="setCategory('berline-e-compatte',this)" class="cat-btn pill-btn" style="padding:0.48rem 0.85rem">Berline &amp; Compatte</button>
                <button type="button" onclick="setCategory('suv-e-crossover',this)" class="cat-btn pill-btn" style="padding:0.48rem 0.85rem">SUV &amp; Crossover</button>
                <button type="button" onclick="setCategory('auto-ibride',this)" class="cat-btn pill-btn" style="padding:0.48rem 0.85rem">Auto Ibride</button>
                <button type="button" onclick="setCategory('moto-e-scooter',this)" class="cat-btn pill-btn" style="padding:0.48rem 0.85rem">Moto &amp; Scooter</button>
            </div>
            <div id="modelsGrid" class="cols-3">{all_cards}</div>
        </section>
    </main>
    {get_footer(brands_list, din_list, tires_list)}
    <script>
    const BRAND_MODELS = {brand_models_json};
    {search_js}
    function updateCfgModels() {{
        const b = document.getElementById('cfgBrand').value;
        const mSel = document.getElementById('cfgModel');
        mSel.innerHTML = '<option value="">2. Scegli Modello...</option>';
        if (!b || !BRAND_MODELS[b]) {{
            mSel.disabled = true;
            mSel.style.opacity = '0.75';
            return;
        }}
        BRAND_MODELS[b].forEach(function(item) {{
            const opt = document.createElement('option');
            opt.value = item.id;
            opt.textContent = item.name + ' (' + item.din + ')';
            mSel.appendChild(opt);
        }});
        mSel.disabled = false;
        mSel.style.opacity = '1';
        if (BRAND_MODELS[b].length === 1) {{
            mSel.value = BRAND_MODELS[b][0].id;
        }}
    }}
    function enableCfgGo() {{}}
    function goCfgVehicle() {{
        const mid = document.getElementById('cfgModel').value;
        const b = document.getElementById('cfgBrand').value;
        if (mid) {{
            window.location.href = '/modello/' + mid + '/';
        }} else if (b) {{
            window.location.href = '/marca/' + b + '/';
        }} else {{
            document.getElementById('cfgBrand').focus();
        }}
    }}
    let currentCat='all';
    function setCategory(c,btn){{currentCat=c;document.querySelectorAll('.cat-btn').forEach(b=>{{b.className='cat-btn pill-btn';b.style.padding='0.48rem 0.85rem';}});btn.className='cat-btn cta-carbon';btn.style.padding='0.48rem 0.85rem';btn.style.fontSize='0.75rem';filterModels();}}
    function filterModels(){{const q=document.getElementById('searchInput').value.toLowerCase().trim(),bs=document.getElementById('brandSelect').value,ex=(q===''&&currentCat==='all'&&bs==='all')?'block':'none';document.getElementById('bestsellerSection').style.display=ex;document.getElementById('recentSection').style.display=ex;let v=0;document.querySelectorAll('#modelsGrid .model-card').forEach(c=>{{const ok=matchQ(c.getAttribute('data-search'),q)&&(currentCat==='all'||c.getAttribute('data-cat')===currentCat)&&(bs==='all'||c.getAttribute('data-brand')===bs);c.style.display=ok?'flex':'none';if(ok)v++;}});document.getElementById('resultsCounter').textContent='Visualizzati: '+v+' veicoli';}}
    </script>{COMMON_JS}</body></html>"""


def write_urlset_xml(filepath, entries):
    ns = "http" + "://www.sitemaps.org/schemas/sitemap/0.9"
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="{ns}">\n{"".join(entries)}\n</urlset>')


def generate_pinterest_cover_png(filepath):
    w, h = 1000, 1500
    c_carbon = bytes((11, 15, 25))
    c_grid = bytes((30, 41, 59))
    c_white = bytes((248, 250, 252))
    c_orange = bytes((249, 115, 22))
    c_cobalt = bytes((37, 99, 235))
    c_ink = bytes((15, 23, 42))
    c_border = bytes((203, 213, 225))
    c_green = bytes((22, 163, 74))

    rows = [bytearray(c_carbon * w) for _ in range(h)]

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

    fill_rect(0, 0, w, 26, c_orange)
    fill_rect(0, h - 26, w, h, c_orange)
    fill_rect(85, 130, 915, 1370, c_white)
    fill_rect(85, 130, 915, 150, c_cobalt)

    fill_rect(260, 310, 740, 610, c_carbon)
    fill_rect(280, 330, 720, 590, c_grid)
    fill_rect(330, 282, 410, 310, c_cobalt)
    fill_rect(590, 282, 670, 310, c_orange)
    fill_rect(340, 400, 480, 520, c_orange)
    fill_rect(520, 400, 660, 520, c_white)

    font_5x7 = {
        "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
        "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
        "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
        "D": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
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

    draw_centered_text("RICAMBIAUTO", 700, 12, c_ink)
    draw_centered_text("CHECK OEM", 805, 11, c_orange)
    fill_rect(180, 920, 820, 926, c_border)
    draw_centered_text("DATABASE AUTO E MOTO", 975, 6, c_cobalt)
    draw_centered_text("COMPATIBILITA VERIFICATA", 1060, 5, c_green)
    fill_rect(180, 1150, 820, 1245, c_carbon)
    draw_centered_text("RICAMBIAUTOCHECK.IT", 1180, 5, c_white)

    raw_data = b"".join(b"\x00" + bytes(r) for r in rows)
    compressed = zlib.compress(raw_data, level=6)

    def png_chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    with open(filepath, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr) + png_chunk(b"IDAT", compressed) + png_chunk(b"IEND", b""))


def ping_indexnow(url_list):
    host = DOMINIO_SITO.replace("https" + "://", "").replace("http" + "://", "").strip("/")
    payload = {"host": host, "key": INDEXNOW_KEY, "keyLocation": f"{DOMINIO_SITO}/{INDEXNOW_KEY}.txt", "urlList": url_list[:10000]}
    # api.indexnow.org inoltra a Bing: se risponde 403 (sito non ancora verificato lato Bing)
    # si ripiega su Yandex, che accetta la stessa chiave.
    for endpoint in (INDEXNOW_ENDPOINT, INDEXNOW_FALLBACK_ENDPOINT):
        try:
            res = requests.post(endpoint, json=payload, timeout=15)
            print(f"[IndexNow] {endpoint} per {len(url_list)} URL -> HTTP {res.status_code}")
            if res.status_code in (200, 202):
                return
            print(f"[IndexNow] Risposta: {res.text[:200]}")
        except Exception as e:
            print(f"[IndexNow] Avviso ({endpoint}): {e}")


def brand_key(item):
    """Slug marca coerente con brands_map (prima parte prima di '/')."""
    return slugify(item["marca"].split("/")[0].strip())


_SEEN_HEAD = {"title": {}, "desc": {}}
_TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S)
_DESC_RE = re.compile(r'<meta name="description" content="(.*?)"')


def ensure_unique_head(rel_dir, content):
    """Garantisce <title> e meta description univoci: se gia usati da un'altra pagina aggiunge un riferimento."""
    tag = rel_dir.strip("/").split("/")[-1] or "home"
    for kind, rx in (("title", _TITLE_RE), ("desc", _DESC_RE)):
        m = rx.search(content)
        if not m:
            continue
        val = m.group(1)
        seen = _SEEN_HEAD[kind]
        if val in seen and seen[val] != rel_dir:
            new_val = f"{val} [Rif. {tag}]"
            content = content.replace(val, new_val)
            val = new_val
        seen.setdefault(val, rel_dir)
    return content


def write_dir_html(rel_dir, html_content):
    if rel_dir and rel_dir != "mappa-completa" and "</main>" in html_content and "utm_medium=box_articolo" not in html_content:
        _cta_box = (
            '<section aria-label="Verifica Preventivo AI" style="max-width:1120px;margin:2.25rem auto 0.5rem;padding:1.5rem;'
            'background:linear-gradient(135deg,#0f172a 0%,#1e293b 100%);border:1px solid rgba(249,115,22,0.4);'
            'border-radius:14px;box-shadow:0 10px 25px -5px rgba(0,0,0,0.35)">'
            '<div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:1.25rem">'
            '<div style="flex:1 1 320px">'
            '<span style="display:inline-block;font-size:11px;font-weight:800;letter-spacing:0.08em;text-transform:uppercase;'
            'color:#fb923c;background:rgba(249,115,22,0.14);border:1px solid rgba(249,115,22,0.3);padding:3px 9px;'
            'border-radius:6px;margin-bottom:0.65rem">STRUMENTO GRATUITO PER AUTOMOBILISTI</span>'
            '<h2 style="margin:0 0 0.5rem;font-size:1.25rem;line-height:1.3;font-weight:800;color:#f8fafc">'
            'Hai gi&agrave; un preventivo del meccanico? Controlla subito se il prezzo &egrave; onesto</h2>'
            '<p style="margin:0;font-size:0.95rem;line-height:1.55;color:#cbd5e1">'
            'Carica la foto o il PDF del preventivo su PreventivoGiusto AI: in 5 secondi confronta ogni ricambio '
            'con i prezzi medi online e ti mostra eventuali alternative compatibili.</p>'
            '</div>'
            '<div style="flex:0 0 auto">'
            '<a href="https://preventivogiusto.vercel.app/?utm_source=ricambiautocheck&amp;utm_medium=box_articolo" '
            'target="_blank" rel="noopener noreferrer" style="display:inline-flex;align-items:center;gap:0.4rem;'
            'background:#f97316;color:#ffffff;font-weight:800;font-size:0.95rem;padding:0.85rem 1.35rem;'
            'border-radius:10px;text-decoration:none;box-shadow:0 4px 14px rgba(249,115,22,0.35)">'
            'Analizza il tuo preventivo gratis &rarr;</a>'
            '</div></div></section>'
        )
        html_content = html_content.replace("</main>", _cta_box + "</main>", 1)
    html_content = ensure_unique_head(rel_dir, html_content)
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
        if not is_moto_or_scooter(item):
            write_dir_html(f"tergicristalli/{item['id']}", generate_wiper_page(item, db, brands_list, din_list, tires_list, today_str))
            write_dir_html(f"catene-neve/{item['id']}", generate_chains_page(item, db, brands_list, din_list, tires_list, today_str))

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

    for r_slug, r_meta in RICAMBI_HUBS.items():
        write_dir_html(f"ricambi/{r_slug}", generate_ricambi_hub_page(r_slug, r_meta, db, brands_list, din_list, tires_list, today_str))

    generate_static_pages(brands_map, brands_list, din_list, tires_list, len(db), today_str)
    _write_marca_index_page(brands_list, DOMINIO_SITO, "RicambiAutoCheck", "modelli", "Trasparenza Affiliazione In qualità di Affiliato Amazon, ricevo un guadagno dagli acquisti idonei. Partecipo inoltre ai programmi eBay Partner Network e Awin (commissioni senza costi aggiuntivi per l'utente).")
    write_dir_html("", generate_index_page(db, brands_map, brands_list, din_list, tires_list, today_str))

    all_urls = [f"{DOMINIO_SITO}/", f"{DOMINIO_SITO}/mappa-completa/", f"{DOMINIO_SITO}/metodo-di-verifica/", f"{DOMINIO_SITO}/privacy-e-note-legali/"]
    xml_pagine = [f"<url><loc>{u}</loc><lastmod>{today_iso}</lastmod><priority>0.9</priority></url>" for u in all_urls]
    xml_veicoli, xml_guide_diag, xml_tergi_catene, xml_hubs, rss_items, llms_lines = [], [], [], [], [], []

    for c_slug in CATEGORIES_META:
        u = f"{DOMINIO_SITO}/categoria/{c_slug}/"
        all_urls.append(u)
        xml_pagine.append(f"<url><loc>{u}</loc><lastmod>{today_iso}</lastmod><priority>0.9</priority></url>")
    for r_slug in RICAMBI_HUBS:
        u = f"{DOMINIO_SITO}/ricambi/{r_slug}/"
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
        all_urls.extend([p_u, g_u])
        xml_veicoli.append(f"<url><loc>{p_u}</loc><lastmod>{today_iso}</lastmod><priority>0.85</priority></url>")
        xml_guide_diag.append(f"<url><loc>{g_u}</loc><lastmod>{today_iso}</lastmod><priority>0.75</priority></url>")

        if not is_moto_or_scooter(item):
            w_u = f"{DOMINIO_SITO}/tergicristalli/{item['id']}/"
            c_u = f"{DOMINIO_SITO}/catene-neve/{item['id']}/"
            all_urls.extend([w_u, c_u])
            xml_tergi_catene.append(f"<url><loc>{w_u}</loc><lastmod>{today_iso}</lastmod><priority>0.8</priority></url>")
            xml_tergi_catene.append(f"<url><loc>{c_u}</loc><lastmod>{today_iso}</lastmod><priority>0.8</priority></url>")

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
    write_urlset_xml(os.path.join(OUTPUT_DIR, "sitemap-tergi-catene.xml"), xml_tergi_catene)
    write_urlset_xml(os.path.join(OUTPUT_DIR, "sitemap-gomme-batterie.xml"), xml_hubs)

    s_ns = "http" + "://www.sitemaps.org/schemas/sitemap/0.9"
    subs = ["sitemap-pagine.xml", "sitemap-veicoli.xml", "sitemap-guide-diagnosi.xml", "sitemap-tergi-catene.xml", "sitemap-gomme-batterie.xml"]
    with open(os.path.join(OUTPUT_DIR, "sitemap.xml"), "w", encoding="utf-8") as out:
        out.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="{s_ns}">\n' + "".join([f"<sitemap><loc>{DOMINIO_SITO}/{s}</loc><lastmod>{today_iso}</lastmod></sitemap>" for s in subs]) + "\n</sitemapindex>")

    rss_media_ns = "http" + "://search.yahoo.com/mrss/"
    with open(os.path.join(OUTPUT_DIR, "feed.xml"), "w", encoding="utf-8") as out:
        out.write(
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<rss version="2.0" xmlns:media="{rss_media_ns}">'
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
        out.write(f"User-agent: *\nAllow: /\nDisallow: /cdn-cgi/\nSitemap: {DOMINIO_SITO}/sitemap.xml\n")
    with open(os.path.join(OUTPUT_DIR, f"{INDEXNOW_KEY}.txt"), "w", encoding="utf-8") as out:
        out.write(INDEXNOW_KEY)
    pages_dev_src = "https" + "://ricambi-auto.pages.dev/*"
    prod_dst = "https" + "://ricambiautocheck.it/:splat"
    with open(os.path.join(OUTPUT_DIR, "_redirects"), "w", encoding="utf-8") as out:
        out.write(f"{pages_dev_src} {prod_dst} 301\n")
    with open(os.path.join(OUTPUT_DIR, "_headers"), "w", encoding="utf-8") as out:
        out.write("/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n\n/*.xml\n  Cache-Control: public, max-age=3600\n")

    ping_indexnow(all_urls)
    print(f"Portale ricambiautocheck.it v4.6 Team Edition generato: {len(all_urls)} pagine!")


if __name__ == "__main__":
    main()
    _ensure_marca_in_sitemap(DOMINIO_SITO, os.path.join(os.path.dirname(os.path.abspath(__file__)), "public"))
