"""Bozza del registro delle attività di trattamento (GDPR, art. 30, par. 1)."""
import csv
import io
import re

TITOLARE = [
    ("nome", "Nome o ragione sociale del titolare", True),
    ("contatti", "Recapiti del titolare", True),
    ("contitolari", "Eventuali contitolari e recapiti", False),
    ("rappresentante", "Eventuale rappresentante nell'Unione", False),
    ("dpo", "Recapiti del responsabile della protezione dei dati, se nominato", False),
]
CAMPI = [  # id, domanda, lettera dell'art. 30 par. 1, obbligatorio
    ("nome", "Nome del trattamento (es. gestione iscrizioni)", "", True),
    ("finalita", "Per quale scopo si usano i dati?", "b", True),
    ("interessati", "Di chi sono i dati? (es. clienti, dipendenti)", "c", True),
    ("dati", "Quali dati? (es. nome, e-mail, certificato medico)", "c", True),
    ("destinatari", "A chi vengono comunicati?", "d", True),
    ("trasferimenti", "Vanno fuori dallo Spazio economico europeo? Dove e con quali garanzie?", "e", False),
    ("cancellazione", "Quando vengono cancellati?", "f", True),
    ("sicurezza", "Quali misure di sicurezza ci sono?", "g", True),
    ("base_giuridica", "Base giuridica (non richiesta dall'art. 30, ma utile)", "", False),
]
RE_PARTICOLARI = (r"salute|sanitar|medic|disabil|allergi|biometric|genetic|impront|religio|sindacal|"
                  r"politic|etni|razz|orientamento sessuale|vita sessuale")
RE_DURATA = r"\d+|\b(?:un|due|tre|cinque|dieci)\b (?:mes|ann|giorn)|fino a|alla fine|al termine|revoca"
RE_GARANZIE = r"adeguatezza|clausole|norme vincolanti|garanzi|data privacy framework"


def _vuoto(valore):
    return not str(valore or "").strip()


def controlla(dati):
    """Elenco delle lacune e dei punti da approfondire."""
    avvisi = []
    for campo, etichetta, obbligatorio in TITOLARE:
        if obbligatorio and _vuoto(dati.get("titolare", {}).get(campo)):
            avvisi.append(f"Titolare: manca \"{etichetta}\" (art. 30, par. 1, lett. a).")
    for i, t in enumerate(dati.get("trattamenti", []), 1):
        nome = t.get("nome") or f"trattamento {i}"
        for campo, etichetta, lettera, obbligatorio in CAMPI:
            if obbligatorio and _vuoto(t.get(campo)):
                avvisi.append(f"{nome}: manca la risposta a \"{etichetta}\""
                              + (f" (art. 30, par. 1, lett. {lettera})." if lettera else "."))
        if re.search(RE_PARTICOLARI, str(t.get("dati", "")), re.IGNORECASE):
            avvisi.append(f"{nome}: sembrano esserci categorie particolari di dati. Serve una condizione "
                          "dell'art. 9, par. 2; valuta anche la valutazione d'impatto (art. 35).")
        if re.search(r"minor|bambin|alunn|student", str(t.get("interessati", "")), re.IGNORECASE):
            avvisi.append(f"{nome}: riguarda probabilmente minori, a cui il GDPR riconosce una protezione specifica.")
        if not _vuoto(t.get("cancellazione")) and not re.search(RE_DURATA, t["cancellazione"], re.IGNORECASE):
            avvisi.append(f"{nome}: il termine di cancellazione è generico.")
        tr = str(t.get("trasferimenti", "")).strip()
        if tr and not re.match(r"(?:no|nessun\w*)\b", tr, re.IGNORECASE) and not re.search(RE_GARANZIE, tr, re.IGNORECASE):
            avvisi.append(f"{nome}: c'è un trasferimento ma non sono indicate le garanzie (artt. 44-49).")
    if not dati.get("trattamenti"):
        avvisi.append("Non è stato inserito nessun trattamento.")
    return avvisi


def in_markdown(dati):
    pulisci = lambda v: " ".join(str(v).split()).replace("|", "\\|") if not _vuoto(v) else "**DA COMPLETARE**"
    righe = ["# Registro delle attività di trattamento (bozza)", "",
             "Regolamento (UE) 2016/679, articolo 30, paragrafo 1.", "", "## Titolare", ""]
    for campo, etichetta, obbligatorio in TITOLARE:
        valore = dati.get("titolare", {}).get(campo)
        if obbligatorio or not _vuoto(valore):
            righe.append(f"- {etichetta}: {pulisci(valore)}")
    for i, t in enumerate(dati.get("trattamenti", []), 1):
        righe += ["", f"## {i}. {pulisci(t.get('nome'))}", "", "| Voce | Contenuto | Art. 30 |", "|---|---|---|"]
        for campo, etichetta, lettera, obbligatorio in CAMPI[1:]:
            valore = pulisci(t.get(campo)) if obbligatorio or not _vuoto(t.get(campo)) else "non indicato"
            righe.append(f"| {etichetta} | {valore} | {'par. 1, lett. ' + lettera + ')' if lettera else ''} |")
    avvisi = controlla(dati)
    righe += ["", "## Da completare o verificare", ""] + ([f"- {a}" for a in avvisi] or ["Nessuna lacuna evidente."])
    righe += ["", "Bozza generata automaticamente: va verificata, datata e tenuta aggiornata da chi ne è responsabile."]
    return "\n".join(righe) + "\n"


def in_csv(dati):
    def cella(v):
        v = " ".join(str(v or "").split())
        # Un valore che inizia così verrebbe eseguito come formula da Excel.
        return "'" + v if v[:1] in ("=", "+", "-", "@") else v
    uscita = io.StringIO()
    w = csv.writer(uscita, delimiter=";")
    w.writerow(["Titolare", "Recapiti", *[c[1] for c in CAMPI]])
    titolare = dati.get("titolare", {})
    for t in dati.get("trattamenti", []):
        w.writerow([cella(titolare.get("nome")), cella(titolare.get("contatti")), *[cella(t.get(c[0])) for c in CAMPI]])
    return uscita.getvalue()


def chiedi_da_terminale(leggi=input):
    dati = {"titolare": {}, "trattamenti": []}
    print("Premi Invio per lasciare vuota una voce.\n")
    for campo, etichetta, _ in TITOLARE:
        dati["titolare"][campo] = leggi(f"{etichetta}: ").strip()
    while True:
        print(f"\nTrattamento {len(dati['trattamenti']) + 1}")
        dati["trattamenti"].append({c[0]: leggi(f"{c[1]}: ").strip() for c in CAMPI})
        if leggi("\nAggiungere un altro trattamento? (s/n) ").strip().lower() != "s":
            return dati
