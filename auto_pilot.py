import json
import os
import re
import time
import requests

DB_FILE = "database.json"
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")


def discover_models():
    preferred = ["models/gemini-flash-latest", "models/gemini-2.5-flash", "models/gemini-2.0-flash"]
    if not GEMINI_API_KEY:
        return []
    url = "https" + "://[generativelanguage.googleapis.com/v1beta/models](https://generativelanguage.googleapis.com/v1beta/models)"
    try:
        res = requests.get(url, headers={"x-goog-api-key": GEMINI_API_KEY}, timeout=10)
        res.raise_for_status()
        available = {m.get("name", "") for m in res.json().get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])}
        chosen = [m for m in preferred if m in available]
        return chosen if chosen else preferred
    except Exception:
        return preferred


def fetch_batch(existing_names, candidate_models, focus_hint):
    if not GEMINI_API_KEY or not candidate_models:
        return []
    prompt = f"""
    Sei un ingegnere automobilistico e ricambista italiano.
    Genera esattamente 6 NUOVI veicoli ({focus_hint}) molto diffusi in Italia NON presenti in questo elenco:
    {', '.join(existing_names[-120:])}

    REGOLE TASSATIVE:
    - Inserisci dati tecnici reali e verificati (sigla DIN batteria L1/L2/L3/L4/B20R/YTZ/YTX, Ah, spunto A, tecnologia EFB o AGM per Start&Stop, misure in mm, polo DX o SX, misure spazzole tergicristallo in mm e attacco, misure pneumatici comuni).
    - Nelle categorie usa solo una di queste: "Auto Utilitarie e Citycar", "Auto Berline e Compatte", "SUV e Crossover", "Auto Ibride e Citycar", "Moto e Scooter".
    - Restituisci SOLO un array JSON valido di 6 oggetti con queste chiavi esatte:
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
        "avviso_compatibilita": "Avviso tecnico specifico su Start&Stop, codifica BMS o catene 7 mm.",
        "fascia_prezzo_batteria": "€90 - €145",
        "fascia_prezzo_tergi": "€20 - €32",
        "fascia_prezzo_catene": "€45 - €89"
      }}
    ]
    """
    payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json"}}
    for model_name in candidate_models:
        url = "https" + f"://[generativelanguage.googleapis.com/v1beta/](https://generativelanguage.googleapis.com/v1beta/){model_name}:generateContent"
        try:
            res = requests.post(url, headers={"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"}, json=payload, timeout=25)
            if res.status_code in (404, 429) or res.status_code >= 500:
                continue
            res.raise_for_status()
            raw = res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            if raw.startswith("```"):
                raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.DOTALL).strip()
            data = json.loads(raw)
            if isinstance(data, list):
                return data
        except Exception as e:
            print(f"[AutoPilot] Errore su {model_name}: {e}")
    return []


def main():
    with open(DB_FILE, "r", encoding="utf-8") as f:
        db = json.load(f)

    existing_ids = {x["id"] for x in db}
    existing_names = [f"{x['marca']} {x['modello']}" for x in db]
    models = discover_models()

    required_keys = {
        "marca", "modello", "categoria", "codice_batteria_din", "codice_oem",
        "dimensioni_batteria_mm", "spazzole_tergicristallo", "misure_pneumatici",
        "lampadine_fari", "avviso_compatibilita", "fascia_prezzo_batteria",
        "fascia_prezzo_tergi", "fascia_prezzo_catene"
    }

    added = 0
    for hint in [
        "auto utilitarie, berline e SUV venduti in Italia tra il 2012 e il 2026",
        "auto ibride, crossover, station wagon e moto o scooter molto diffusi in Italia"
    ]:
        batch = fetch_batch(existing_names, models, hint)
        for item in batch:
            if not isinstance(item, dict) or not required_keys.issubset(item.keys()):
                continue
            vid = slugify(item.get("id") or f"{item['marca']}-{item['modello']}")
            if not vid or vid in existing_ids:
                continue
            item["id"] = vid
            db.append(item)
            existing_ids.add(vid)
            existing_names.append(f"{item['marca']} {item['modello']}")
            added += 1
        time.sleep(3.5)

    if added > 0:
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(db, f, ensure_ascii=False, indent=2)
    print(f"[AutoPilot] Aggiunti {added} nuovi veicoli. Totale catalogo: {len(db)}.")


if __name__ == "__main__":
    main()
