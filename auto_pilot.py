import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from difflib import SequenceMatcher
import requests

DB_FILE = "database.json"
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
TARGET_NUOVI_PER_RUN = 12   # nuovi veicoli da aggiungere a ogni esecuzione automatica
BATCH_SIZE = 5              # veicoli richiesti per singola chiamata
NET_RETRIES = 3             # tentativi per modello in caso di errore di rete/JSON
MAX_TENTATIVI = 8           # limite chiamate per run (evita loop infiniti; ~1 chiamata ogni 3.5s, ben sotto il limite free)
# Ricambi con codici OEM/aftermarket reali richiesti per ogni nuovo veicolo
CAMPI_RICAMBI = ("filtro_olio", "filtro_aria", "filtro_abitacolo", "pastiglie_freno")

# Lunghezze standard DIN (in mm) con tolleranza per evitare errori AI
DIN_LENGTH_RANGES = {
    "L0": (170, 182),
    "L1": (200, 215),
    "L1B": (200, 215),
    "L2": (236, 248),
    "L3": (272, 285),
    "L4": (308, 322),
    "L5": (346, 360),
}

STOPWORDS_MODEL = {
    "auto", "moto", "scooter", "benzina", "diesel", "gpl", "metano",
    "start", "stop", "start&stop", "cv", "kw", "porte", "serie",
    "nuova", "nuovo", "restyling", "my", "euro", "versione"
}


def strip_accents(text):
    norm = unicodedata.normalize("NFD", str(text))
    return "".join(ch for ch in norm if unicodedata.category(ch) != "Mn")


def slugify(text):
    clean = strip_accents(text).lower()
    return re.sub(r"[^a-z0-9]+", "-", clean).strip("-")


def normalize_brand(brand):
    b = strip_accents(brand).lower().split("/")[0].strip()
    b = re.sub(r"[^a-z0-9]+", " ", b).strip()
    return b


def canonical_model_tokens(marca, modello):
    b_norm = normalize_brand(marca)
    m_clean = strip_accents(modello).lower()
    # Rimuove contenuto tra parentesi e intervalli di anni (es. 2012-2020, 12-19)
    m_clean = re.sub(r"\([^)]*\)", " ", m_clean)
    m_clean = re.sub(r"\b(?:19|20)\d{2}\s*[-/]\s*(?:19|20)?\d{2}\b", " ", m_clean)
    m_clean = re.sub(r"\b(?:19|20)\d{2}\b", " ", m_clean)
    # Separa numeri attaccati a unita (es. 69cv -> 69 cv)
    m_clean = re.sub(r"(\d+)(cv|kw)\b", r"\1 \2", m_clean)
    raw_tokens = re.findall(r"[a-z0-9]+", m_clean)

    brand_parts = set(b_norm.split())
    tokens = []
    for tok in raw_tokens:
        if tok in brand_parts or tok in STOPWORDS_MODEL:
            continue
        tokens.append(tok)
    return b_norm, tokens


def build_canonical_key(marca, modello):
    b_norm, tokens = canonical_model_tokens(marca, modello)
    return f"{b_norm}::{' '.join(tokens)}"


def is_duplicate_vehicle(candidate, existing_records):
    cand_id = slugify(candidate.get("id") or f"{candidate['marca']}-{candidate['modello']}")
    cand_brand, cand_tokens = canonical_model_tokens(candidate["marca"], candidate["modello"])
    cand_key = f"{cand_brand}::{' '.join(cand_tokens)}"
    cand_str = " ".join(cand_tokens)
    cand_set = set(cand_tokens)

    for rec in existing_records:
        if cand_id == rec["id"]:
            return True, f"ID identico ({cand_id})"
        if cand_key == rec["canonical_key"]:
            return True, f"Chiave canonica identica ({cand_key})"

        if cand_brand == rec["brand_norm"]:
            rec_str = rec["model_str"]
            rec_set = rec["model_set"]

            # Controllo somiglianza stringa modello
            seq_ratio = SequenceMatcher(None, cand_str, rec_str).ratio()
            if seq_ratio >= 0.84:
                return True, f"Modello troppo simile ({cand_str} ~ {rec_str}, {seq_ratio:.2f})"

            # Controllo sovrapposizione token (es. stesso modello con allestimento leggermente diverso)
            if cand_set and rec_set:
                inter = len(cand_set & rec_set)
                union = len(cand_set | rec_set)
                jaccard = inter / union
                if jaccard >= 0.75:
                    return True, f"Token sovrapposti ({cand_str} vs {rec_str}, J={jaccard:.2f})"

    return False, ""


def validate_technical_specs(item):
    required_keys = {
        "marca", "modello", "categoria", "codice_batteria_din", "codice_oem",
        "dimensioni_batteria_mm", "spazzole_tergicristallo", "misure_pneumatici",
        "lampadine_fari", "avviso_compatibilita", "fascia_prezzo_batteria",
        "fascia_prezzo_tergi", "fascia_prezzo_catene"
    }
    if not isinstance(item, dict) or not required_keys.issubset(item.keys()):
        return False, "Campi obbligatori mancanti"

    for k in required_keys:
        if not isinstance(item[k], str) or len(item[k].strip()) < 2:
            return False, f"Campo vuoto o non valido: {k}"

    for k in CAMPI_RICAMBI:
        val = item.get(k)
        if not isinstance(val, str) or len(val.strip()) < 4 or not re.search(r"\d", val):
            return False, f"Codice ricambio mancante o privo di codice: {k}"

    din_str = item["codice_batteria_din"].strip()
    dim_str = item["dimensioni_batteria_mm"].strip()
    tires_str = item["misure_pneumatici"].strip()
    price_bat = item["fascia_prezzo_batteria"].strip()

    # 1. Verifica che la sigla batteria contenga uno standard riconosciuto
    if not re.search(r"\b(L0|L1B|L1|L2|L3|L4|L5|B19|B20|B24|D23|D26|D31|YTZ\w+|YTX\w+|YB\w+|12N\w+|AGM|EFB)\b", din_str, re.IGNORECASE):
        return False, f"Sigla batteria DIN/moto non riconosciuta: {din_str}"

    # 2. Verifica coerenza lunghezza in mm rispetto alla sigla DIN europea
    din_match = re.match(r"^(L1B|L0|L1|L2|L3|L4|L5)\b", din_str, re.IGNORECASE)
    dim_match = re.search(r"(\d{3})\s*[xX×]\s*(\d{3})\s*[xX×]\s*(\d{3})", dim_str)
    if not dim_match:
        return False, f"Dimensioni mm malformate: {dim_str}"

    length_mm = int(dim_match.group(1))
    if din_match:
        code = din_match.group(1).upper()
        min_l, max_l = DIN_LENGTH_RANGES[code]
        if not (min_l <= length_mm <= max_l):
            return False, f"Incoerenza DIN {code} con lunghezza {length_mm} mm"

    # 3. Verifica indicazione polarità
    if not re.search(r"polo\s*(dx|sx)", dim_str, re.IGNORECASE):
        return False, f"Polarità DX/SX mancante in: {dim_str}"

    # 4. Verifica almeno una misura pneumatico valida (es. 205/55 R16)
    if not re.search(r"\b\d{3}/\d{2}\s*R?\d{2}\b", tires_str, re.IGNORECASE):
        return False, f"Misura pneumatici non valida: {tires_str}"

    # 5. Verifica fascia prezzo
    if "€" not in price_bat or not re.search(r"\d+", price_bat):
        return False, f"Fascia prezzo batteria non valida: {price_bat}"

    return True, "OK"


def discover_models():
    preferred = ["models/gemini-flash-lite-latest", "models/gemini-2.5-flash", "models/gemini-2.0-flash"]
    if not GEMINI_API_KEY:
        return []
    url = "https" + "://generativelanguage.googleapis.com/v1beta/models"
    try:
        res = requests.get(url, headers={"x-goog-api-key": GEMINI_API_KEY}, timeout=10)
        res.raise_for_status()
        available = {
            m.get("name", "")
            for m in res.json().get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])
        }
        chosen = [m for m in preferred if m in available]
        return chosen if chosen else preferred
    except Exception:
        return preferred


def fetch_batch(existing_names, candidate_models, focus_hint):
    if not GEMINI_API_KEY or not candidate_models:
        return []
    prompt = f"""
    Sei un ingegnere automobilistico e ricambista italiano.
    Genera esattamente {BATCH_SIZE} NUOVI veicoli ({focus_hint}) molto diffusi in Italia NON presenti e NON varianti di questo elenco:
    {', '.join(existing_names[-150:])}

    REGOLE TASSATIVE:
    - Scegli modelli e generazioni chiaramente distinti da quelli già in elenco (evita duplicati con nomi diversi).
    - Rispetta le misure reali DIN: L1 = 207x175x190 mm, L2 = 242x175x190 mm, L3 = 278x175x190 mm, L4 = 315x175x190 mm, L5 = 353x175x190 mm.
    - Per ogni veicolo indica codici OEM o aftermarket REALI e verificabili (es. Mann-Filter, Bosch, Mahle, Brembo, Ferodo) per filtro olio, filtro aria, filtro abitacolo e pastiglie freno anteriori nei campi dedicati. Se non conosci il codice reale con certezza, scegli un altro modello: non inventare codici.
    - Indica sempre "(Polo DX)" oppure "(Polo SX)" nelle dimensioni batteria.
    - Nelle categorie usa solo una di queste: "Auto Utilitarie e Citycar", "Auto Berline e Compatte", "SUV e Crossover", "Auto Ibride e Citycar", "Moto e Scooter".
    - Restituisci SOLO un array JSON valido di {BATCH_SIZE} oggetti con queste chiavi esatte:
    [
      {{
        "id": "slug-marca-modello",
        "marca": "Marca",
        "modello": "Modello e Motorizzazione (Anni)",
        "categoria": "Auto Utilitarie e Citycar",
        "codice_batteria_din": "L2 60Ah 640A EFB (Start&Stop)",
        "codice_oem": "Codice OEM",
        "dimensioni_batteria_mm": "242 x 175 x 190 mm (Polo DX)",
        "spazzole_tergicristallo": "600 mm Lato Guida + 400 mm Passeggero (Attacco Pinch Tab)",
        "misure_pneumatici": "195/55 R16, 205/45 R17",
        "lampadine_fari": "H7 Anabbagliante",
        "filtro_olio": "Mann-Filter HU 711/51 x / OEM 1109.AY",
        "filtro_aria": "Mann-Filter C 25 114 / OEM 1444.TV",
        "filtro_abitacolo": "Mann-Filter CUK 2243 / OEM 6447.XF",
        "pastiglie_freno": "Brembo P 61 068 anteriori / OEM 77364213",
        "avviso_compatibilita": "Avviso tecnico specifico su Start&Stop, codifica BMS o catene 7 mm.",
        "fascia_prezzo_batteria": "€90 - €145",
        "fascia_prezzo_tergi": "€20 - €32",
        "fascia_prezzo_catene": "€45 - €89"
      }}
    ]
    """
    payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json"}}
    for model_name in candidate_models:
        url = "https" + f"://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent"
        for attempt in range(1, NET_RETRIES + 1):
            try:
                res = requests.post(
                    url,
                    headers={"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"},
                    json=payload,
                    timeout=90
                )
                if res.status_code == 404:
                    break  # modello non disponibile: passa al successivo
                if res.status_code == 429 or res.status_code >= 500:
                    raise requests.RequestException(f"HTTP {res.status_code}")
                res.raise_for_status()
                data = parse_gemini_json(res.json())
                if data:
                    return data
                print(f"[AutoPilot] Risposta vuota o non valida da {model_name} (tentativo {attempt})")
            except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as e:
                print(f"[AutoPilot] Errore su {model_name} (tentativo {attempt}/{NET_RETRIES}): {e}")
            if attempt < NET_RETRIES:
                time.sleep(2 ** attempt)
    return []


def parse_gemini_json(payload):
    """Estrae una lista di dict dalla risposta Gemini; solleva ValueError se malformata."""
    parts = payload["candidates"][0]["content"]["parts"]
    raw = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.DOTALL).strip()
    data = json.loads(raw)  # JSONDecodeError e' una ValueError
    if isinstance(data, dict):
        for v in data.values():
            if isinstance(v, list):
                data = v
                break
    if not isinstance(data, list):
        raise ValueError("la risposta non contiene una lista di veicoli")
    return [x for x in data if isinstance(x, dict)]


def load_db():
    """Carica database.json; interrompe l'esecuzione se illeggibile o con struttura inattesa (mai sovrascriverlo)."""
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            db = json.load(f)
    except (OSError, ValueError) as e:
        sys.exit(f"[AutoPilot] database.json illeggibile ({e}): interrotto senza modifiche.")
    if not isinstance(db, list) or not all(isinstance(x, dict) and x.get("id") and x.get("marca") and x.get("modello") for x in db):
        sys.exit("[AutoPilot] database.json con struttura inattesa: interrotto senza modifiche.")
    return db


def save_db_safely(db):
    """Valida il database, poi scrive in modo atomico (file temporaneo + replace) con backup .bak."""
    ids = [x["id"] for x in db]
    if len(ids) != len(set(ids)):
        raise ValueError("ID duplicati nel database")
    payload = json.dumps(db, ensure_ascii=False, indent=2)
    json.loads(payload)  # round-trip
    shutil.copyfile(DB_FILE, DB_FILE + ".bak")
    tmp = DB_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(payload)
    os.replace(tmp, DB_FILE)


def build_and_audit():
    """Rigenera il sito e lancia audit_site.py. Ritorna True se tutto e' pulito."""
    here = os.path.dirname(os.path.abspath(__file__))
    for cmd in ([sys.executable, "build_site.py"], [sys.executable, "audit_site.py"]):
        r = subprocess.run(cmd, cwd=here)
        if r.returncode != 0:
            print(f"[AutoPilot] {' '.join(cmd[1:])} fallito (exit {r.returncode}).")
            return False
    try:
        import xml.etree.ElementTree as ET
        ET.parse(os.path.join(here, "public", "sitemap.xml"))
    except Exception as e:
        print(f"[AutoPilot] sitemap.xml non valida: {e}")
        return False
    return True


def build_existing_index(db):
    records = []
    for x in db:
        b_norm, toks = canonical_model_tokens(x["marca"], x["modello"])
        records.append({
            "id": x["id"],
            "brand_norm": b_norm,
            "canonical_key": f"{b_norm}::{' '.join(toks)}",
            "model_str": " ".join(toks),
            "model_set": set(toks),
        })
    return records


def main():
    db = load_db()

    existing_records = build_existing_index(db)
    existing_names = [f"{x['marca']} {x['modello']}" for x in db]
    models = discover_models()

    added = 0
    skipped_dup = 0
    skipped_invalid = 0

    hints = [
        "auto utilitarie, berline e SUV venduti in Italia tra il 2012 e il 2026",
        "auto ibride, crossover, station wagon e moto o scooter molto diffusi in Italia",
    ]
    tentativi = 0
    while added < TARGET_NUOVI_PER_RUN and tentativi < MAX_TENTATIVI and models:
        hint = hints[tentativi % len(hints)]
        tentativi += 1
        try:
            batch = fetch_batch(existing_names, models, hint)
        except Exception as e:  # nessun errore imprevisto deve interrompere il run
            print(f"[AutoPilot] Batch saltato per errore imprevisto: {e}")
            batch = []
        for item in batch:
            if added >= TARGET_NUOVI_PER_RUN:
                break
            try:
                is_valid, reason_val = validate_technical_specs(item)
            except Exception as e:
                is_valid, reason_val = False, f"validazione fallita ({e})"
            if not is_valid:
                skipped_invalid += 1
                print(f"[Validatore] Scartato ({item.get('marca', '?')} {item.get('modello', '?')}): {reason_val}")
                continue

            vid = slugify(item.get("id") or f"{item['marca']}-{item['modello']}")
            if not vid:
                skipped_invalid += 1
                continue
            item["id"] = vid

            is_dup, reason_dup = is_duplicate_vehicle(item, existing_records)
            if is_dup:
                skipped_dup += 1
                print(f"[Anti-Doppione] Bloccato: {reason_dup}")
                continue

            db.append(item)
            b_norm, toks = canonical_model_tokens(item["marca"], item["modello"])
            existing_records.append({
                "id": vid,
                "brand_norm": b_norm,
                "canonical_key": f"{b_norm}::{' '.join(toks)}",
                "model_str": " ".join(toks),
                "model_set": set(toks),
            })
            existing_names.append(f"{item['marca']} {item['modello']}")
            added += 1
        time.sleep(15)

    if not GEMINI_API_KEY:
        print("[AutoPilot] GEMINI_API_KEY assente: nessun nuovo veicolo generato.")
    elif added < TARGET_NUOVI_PER_RUN:
        print(f"[AutoPilot] Attenzione: aggiunti {added}/{TARGET_NUOVI_PER_RUN} dopo {tentativi} chiamate.")

    if added > 0:
        try:
            save_db_safely(db)
        except Exception as e:
            sys.exit(f"[AutoPilot] Scrittura database annullata ({e}): database.json invariato.")

    print(
        f"[AutoPilot v3.1] Aggiunti: {added} | Doppioni bloccati: {skipped_dup} | "
        f"Errori tecnici scartati: {skipped_invalid} | Totale catalogo: {len(db)}."
    )

    if "--no-build" in sys.argv:
        return
    # Build + audit prima del commit: se falliscono si ripristina il database e si esce con errore (il workflow non committa).
    if not build_and_audit():
        if added > 0 and os.path.isfile(DB_FILE + ".bak"):
            shutil.copyfile(DB_FILE + ".bak", DB_FILE)
            print("[AutoPilot] database.json ripristinato dal backup.")
        sys.exit(1)
    print("[AutoPilot] Build e audit OK: pronto per il commit.")


if __name__ == "__main__":
    main()
