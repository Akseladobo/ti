#!/usr/bin/env python3
"""Henter priser fra Kassalapp og lager tilbud.json med varer som er satt ned i pris.

Bruk:   KASSALAPP_API_KEY=din_nokkel python3 hent_tilbud.py
        (--alle tar med alle varer, ikke bare de som er satt ned)
"""
import os, sys, json, time, datetime, urllib.request, urllib.parse, urllib.error

BASE = "https://kassal.app/api/v1"
DAGER = 60          # hvor langt tilbake vi leter etter ordinær pris
MIN_RABATT = 0.05   # minst 5 % under ordinær pris regnes som tilbud
PER_SOK = 8         # maks varer per søkeord
SOK = {
    "Kjøtt": ["kyllingfilet", "karbonadedeig", "svinekotelett", "indrefilet", "bacon", "pølser"],
    "Grønnsaker": ["poteter", "brokkoli", "gulrøtter", "tomater", "paprika", "salat"],
    "Ferdigretter": ["lasagne", "fiskeboller", "kjøttkaker", "tikka masala", "tacopakke"],
    "Pizza": ["pizza", "grandiosa", "ristorante"],
    "Brus": ["coca-cola", "pepsi", "fanta", "sprite", "farris"],
    "Godteri": ["smash", "sjokolade", "lakris", "haribo", "superkeff"],
    "Fisk": ["laks", "torsk", "reker", "fiskepinner", "makrell"],
    "Pålegg": ["ost", "skinke", "leverpostei", "kaviar", "salami"],
    "Brød": ["brød", "rundstykker", "loff", "knekkebrød"],
    "Snacks": ["potetgull", "nøtter", "popcorn", "tortillachips"],
    "Frysevarer": ["iskrem", "pommes frites", "frosne grønnsaker", "frossen"],}

def hent(key, path, **params):
    url = BASE + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + key, "Accept": "application/json",
        "User-Agent": "ukens-tilbud/1.0"})
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 401:
                sys.exit("API-nøkkelen ble avvist (401). Sjekk at den er riktig.")
            if e.code == 429:
                time.sleep(65); continue
            print("Feil", e.code, "for", url, file=sys.stderr); return None
        except Exception:
            time.sleep(3)
    return None

def pris(v):
    if isinstance(v, dict):
        v = v.get("price")
    try:
        x = float(v)
        return x if x > 0 else None
    except (TypeError, ValueError):
        return None

def ordinaer(p):
    grense = datetime.date.today() - datetime.timedelta(days=DAGER)
    priser = []
    for h in p.get("price_history") or []:
        try:
            d = datetime.date.fromisoformat(str(h.get("date"))[:10])
        except ValueError:
            continue
        x = pris(h.get("price"))
        if x and d >= grense:
            priser.append(x)
    return max(priser) if priser else None

def lag_vare(p, kat, alle=False):
    na = pris(p.get("current_price"))
    butikk = (p.get("store") or {}).get("name")
    if not na or not butikk or not p.get("name"):
        return None
    ref = ordinaer(p)
    gammel = ref if ref and na <= ref * (1 - MIN_RABATT) else 0
    if not gammel and not alle:
        return None
    return {"name": p["name"], "cat": kat, "price": na, "old": gammel, "unit": "stk",
            "store": butikk, "img": p.get("image") or "", "flyer": p.get("url") or ""}

def main():
    key = os.environ.get("KASSALAPP_API_KEY")
    if not key:
        sys.exit("Sett miljøvariabelen KASSALAPP_API_KEY.")
    alle = "--alle" in sys.argv
    funnet, totalt, med_historikk = {}, 0, 0
    for kat, ordliste in SOK.items():
        for s in ordliste:
            data = hent(key, "/products", search=s, size=100)
            time.sleep(1.2)  # grensen er 60 kall per minutt
            if not data:
                continue
            kandidater = []
            for p in data.get("data", []):
                totalt += 1
                med_historikk += 1 if p.get("price_history") else 0
                v = lag_vare(p, kat, alle)
                if v:
                    kandidater.append(v)
            kandidater.sort(key=lambda v: -(v["old"] - v["price"]) / v["old"] if v["old"] else v["price"])
            for v in kandidater[:PER_SOK]:
                funnet[(v["name"], v["store"])] = v
            print(f"{kat}: {s} -> {len(kandidater)} kandidater")
    ut = sorted(funnet.values(), key=lambda v: (v["cat"], v["name"]))
    with open("tilbud.json", "w", encoding="utf-8") as f:
        json.dump(ut, f, ensure_ascii=False, indent=1)
    print(f"Skrev {len(ut)} varer til tilbud.json ({totalt} varer sjekket)")
    if totalt and not med_historikk:
        print("ADVARSEL: ingen varer hadde price_history i svaret. Kjør med --alle, "
              "eller sjekk API-dokumentasjonen for prishistorikk.", file=sys.stderr)

if __name__ == "__main__":
    main()
