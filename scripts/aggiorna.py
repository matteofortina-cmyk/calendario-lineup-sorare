"""Scarica risultati e orari dei cinque campionati da football-data.org e aggiorna site/data/partite.json.

Uso: FOOTBALL_DATA_TOKEN=... python scripts/aggiorna.py
Solo libreria standard. Se un campionato non risponde o i dati non tornano, i suoi dati restano quelli di prima.
"""
import json, os, pathlib, sys, time, unicodedata, urllib.error, urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

DATI = pathlib.Path(__file__).resolve().parent.parent / "site" / "data"
ROMA = ZoneInfo("Europe/Rome")
API = "https://api.football-data.org/v4/competitions/{}/matches?season={}"
MESI = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()

# campionato della pagina: codice football-data.org, pezzo di nome (senza accenti) -> sigla
LEGHE = {
    "ENG": ("PL", {"arsenal": "ARS", "manchester city": "MCI", "brighton": "BHA", "leeds": "LEE", "liverpool": "LIV", "aston villa": "AVL", "brentford": "BRE", "chelsea": "CHE", "newcastle": "NEW", "hull": "HUL", "tottenham": "TOT", "bournemouth": "BOU", "everton": "EVE", "nottingham": "NFO", "sunderland": "SUN", "coventry": "COV", "manchester united": "MUN", "fulham": "FUL", "crystal palace": "CRY", "ipswich": "IPS"}),
    "SPA": ("PD", {"athletic": "ATH", "osasuna": "OSA", "atletico": "ATM", "alaves": "ALA", "elche": "ELC", "fc barcelona": "BAR", "getafe": "GET", "levante": "LEV", "malaga": "MAL", "celta": "CEL", "coruna": "DEP", "espanyol": "ESP", "rayo": "RAY", "betis": "BET", "real madrid": "RMA", "racing": "RAC", "sociedad": "RSO", "sevilla": "SEV", "valencia": "VAL", "villarreal": "VIL"}),
    "GER": ("BL1", {"koln": "KOE", "union berlin": "FCU", "mainz": "M05", "leverkusen": "B04", "dortmund": "BVB", "monchengladbach": "BMG", "frankfurt": "SGE", "augsburg": "FCA", "bayern": "BAY", "schalke": "S04", "hamburger": "HSV", "leipzig": "RBL", "freiburg": "SCF", "paderborn": "SCP", "elversberg": "ELV", "bremen": "SVW", "hoffenheim": "TSG", "stuttgart": "VFB"}),
    "FRA": ("FL1", {"auxerre": "AUX", "monaco": "ASM", "angers": "ANG", "troyes": "TRO", "lorient": "LOR", "havre": "HAC", "le mans": "LEM", "lille": "LIL", "nice": "NIC", "lyon": "LYO", "marseille": "OLM", "paris fc": "PFC", "paris saint": "PSG", "strasbourg": "STR", "lens": "LEN", "brest": "BRS", "renn": "REN", "toulouse": "TOU"}),
    "POR": ("PPL", {"viseu": "AVI", "nacional": "NAC", "santa clara": "SCL", "estrela": "AMA", "maritimo": "MAR", "casa pia": "CPI", "alverca": "ALV", "arouca": "ARO", "famalicao": "FAM", "porto": "POR", "estoril": "ETO", "gil vicente": "GIL", "moreirense": "MOR", "rio ave": "RAV", "benfica": "BEN", "braga": "BRA", "sporting clube de portugal": "SPO", "sporting cp": "SPO", "guimaraes": "VIT", "vitoria sc": "VIT"}),
}


def piano(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def sigla(squadra, nomi):
    """Sigla della squadra; errore se il nome non corrisponde a una e una sola."""
    for campo in ("name", "shortName"):
        testo = piano(squadra.get(campo))
        trovate = {c for pezzo, c in nomi.items() if pezzo in testo}
        if len(trovate) == 1:
            return trovate.pop()
    raise ValueError(f"squadra non riconosciuta: {squadra.get('name')!r}")


def scarica(codice, stagione, token):
    req = urllib.request.Request(API.format(codice, stagione), headers={"X-Auth-Token": token})
    for prova in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)["matches"]
        except urllib.error.HTTPError as e:
            # 400, 429 e 5xx a volte sono passeggeri: si riprova; 401, 403 e 404 no
            if e.code in (401, 403, 404) or prova == 2:
                raise ValueError(f"HTTP {e.code} {e.read(300).decode('utf-8', 'replace')}") from None
            print(f"{codice}: HTTP {e.code} {e.read(300).decode('utf-8', 'replace')}, riprovo")
        except (urllib.error.URLError, TimeoutError):
            if prova == 2:
                raise
        time.sleep(30 * (prova + 1))


def converti(partite, nomi, prima):
    """Dal formato API a {"r": {CASA-TRASFERTA: [gol, gol]}, "orari": {CASA-TRASFERTA: [data, ora italiana]}}."""
    r, orari, vecchi = {}, {}, prima.get("orari", {})
    # giornata con tutte le partite alla stessa ora: è un orario provvisorio, non ancora scelto dalle TV.
    # L'ultima giornata fa eccezione, perché lì la contemporaneità è vera.
    istanti = {}
    for m in partite:
        istanti.setdefault(m["matchday"], []).append(m["utcDate"])
    ultima = max(istanti)
    provvisorie = {g for g, d in istanti.items() if g != ultima and len(d) > 2 and len(set(d)) == 1}
    for m in partite:
        k = f"{sigla(m['homeTeam'], nomi)}-{sigla(m['awayTeam'], nomi)}"
        stato = m["status"]
        gol = m["score"]["fullTime"]
        if stato in ("FINISHED", "AWARDED") and None not in (gol["home"], gol["away"]):
            r[k] = [gol["home"], gol["away"]]
        quando = datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00")).astimezone(ROMA)
        giorno, ora = quando.strftime("%Y-%m-%d"), quando.strftime("%H:%M")
        if stato in ("POSTPONED", "SUSPENDED", "CANCELLED"):
            orari[k] = [giorno, ""]  # rinviata: ora da definire
        elif m["matchday"] in provvisorie and k not in r:
            orari[k] = [giorno, ""]
        elif stato == "SCHEDULED":  # orario non ancora ufficiale: teniamo quello confermato che avevamo
            orari[k] = vecchi[k] if vecchi.get(k, ["", ""])[1] else [m["utcDate"][:10], ""]
        else:
            orari[k] = [giorno, ora]
    squadre = len(set(nomi.values()))
    attese = squadre * (squadre - 1)
    if len(orari) != attese:
        raise ValueError(f"{len(orari)} partite invece di {attese}")
    perse = [k for k in prima.get("r", {}) if k not in r]
    if len(perse) > 2:
        raise ValueError(f"mancano {len(perse)} risultati che avevamo già, per esempio {perse[:3]}")
    return {"r": r, "orari": orari}


def novita(lega, prima, dopo):
    righe = []
    for k, v in dopo["r"].items():
        if (p := prima.get("r", {}).get(k)) != v:
            righe.append(f"{lega} risultato {k}: {v[0]}-{v[1]}" + (f" (prima {p[0]}-{p[1]})" if p else ""))
    for k, v in dopo["orari"].items():
        p = prima.get("orari", {}).get(k)
        if p and p != v and k not in dopo["r"]:
            righe.append(f"{lega} orario {k}: {' '.join(v).strip()} (prima {' '.join(p).strip()})")
    return righe


def main():
    token = os.environ.get("FOOTBALL_DATA_TOKEN", "").strip()
    if not token:
        print("::warning::Manca il secret FOOTBALL_DATA_TOKEN: nessun dato aggiornato.")
        return 0
    file = DATI / "partite.json"
    dati = json.loads(file.read_text("utf-8"))
    adesso = datetime.now(timezone.utc).astimezone(ROMA)
    stagione = adesso.year if adesso.month >= 7 else adesso.year - 1
    if stagione != dati["stagione"]:
        print(f"::warning::La pagina contiene la stagione {dati['stagione']}: va preparata quella nuova.")
        return 0
    righe, errori = [], []
    for i, (lega, (codice, nomi)) in enumerate(LEGHE.items()):
        time.sleep(7 if i else 0)  # sotto le 10 chiamate al minuto
        prima = dati["leghe"].get(lega, {})
        try:
            dopo = converti(scarica(codice, stagione, token), nomi, prima)
        except Exception as e:  # un campionato che non va non deve fermare gli altri
            errori.append(f"{lega}: {e}")
            continue
        righe += novita(lega, prima, dopo)
        dopo["at"] = f"il {adesso.day} {MESI[adesso.month - 1]}, ore {adesso:%H:%M}"
        dati["leghe"][lega] = dopo
    if len(errori) < len(LEGHE):
        file.write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
    testo = "\n".join(righe) or "Nessuna novità."
    print(testo)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("### Novità\n" + "\n".join("- " + x for x in righe or [testo]) + "\n" + "".join(f"\n**Errore** {e}\n" for e in errori))
    for e in errori:
        print(f"::error::{e}")
    return 1 if errori else 0


if __name__ == "__main__":
    sys.exit(main())
