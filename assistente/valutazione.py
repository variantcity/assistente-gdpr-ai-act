"""Misura quanto bene funzionano la ricerca e le risposte."""
import json
import math
from datetime import date

from . import config, risposta


def carica_domande(percorso=config.DOMANDE):
    with open(percorso, encoding="utf-8") as f:
        return [json.loads(r) for r in f if r.strip()]


def intervallo_wilson(successi, n, z=1.96):
    """Intervallo di confidenza al 95%: con poche domande la percentuale da sola inganna."""
    if n == 0:
        return 0.0, 0.0
    p = successi / n
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    raggio = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centro - raggio), min(1.0, centro + raggio)


def valuta_ricerca(cercatore, domande, metodo, k=config.K_FRAMMENTI, profondita=20, riscrittura="nessuna"):
    """Trovata = almeno uno degli articoli attesi è nei primi k frammenti."""
    presenti = {f.citazione for f in cercatore.frammenti}
    dettagli = []
    for d in (d for d in domande if d["attesi"]):
        assenti = set(d["attesi"]) - presenti
        if assenti:
            raise ValueError(f"domanda {d['id']}: nell'indice non esiste {sorted(assenti)}")
        fonti = cercatore.cerca(d["domanda"], k=profondita, metodo=metodo, riscrittura=riscrittura)
        posizione = next((i for i, f in enumerate(fonti, 1) if f.citazione in d["attesi"]), None)
        dettagli.append({"id": d["id"], "domanda": d["domanda"], "attesi": d["attesi"],
                         "posizione": posizione})
    n = len(dettagli)
    trovate = sum(1 for d in dettagli if d["posizione"] and d["posizione"] <= k)
    prime = sum(1 for d in dettagli if d["posizione"] == 1)
    mrr = sum(1 / d["posizione"] for d in dettagli if d["posizione"]) / n
    return {"metodo": metodo, "riscrittura": riscrittura, "gruppo": domande[0].get("gruppo", ""), "n": n, "k": k, "trovate": trovate, "prime": prime,
            "mrr": mrr, "dettagli": dettagli}


def valuta_risposte(cercatore, domande, metodo="ibrida", avanzamento=print):
    righe = []
    for i, d in enumerate(domande, 1):
        r = risposta.rispondi(d["domanda"], cercatore, metodo=metodo)
        righe.append({
            "id": d["id"], "domanda": d["domanda"], "attesi": d["attesi"], "risposta": r.testo,
            "citate": sorted(r.citate), "inventate": sorted(r.inventate), "astenuta": r.astenuta,
            "giudizio_umano": None,  # da compilare: "corretta", "parziale" o "sbagliata"
        })
        avanzamento(f"  {i}/{len(domande)} {d['id']}")
    return righe


def quota(successi, n):
    if n == 0:
        return "—"
    basso, alto = intervallo_wilson(successi, n)
    return f"{successi}/{n} ({successi / n:.0%}, IC 95% {basso:.0%}–{alto:.0%})"


def rapporto(ricerche, righe=None):
    norme = ", ".join(f"{n.nome} (CELEX {n.celex})" for n in config.NORME)
    testo = [f"# Risultati del {date.today().isoformat()}", "", f"Testi: {norme}", "",
             "## Ricerca", "",
             f"| Domande | Metodo | Riscrittura | Articolo giusto nei primi {ricerche[0]['k']} | Articolo giusto al primo posto | MRR@20 |",
             "|---|---|---|---|---|---|"]
    for r in ricerche:
        testo.append(f"| {r['gruppo']} | {r['metodo']} | {r['riscrittura']} | {quota(r['trovate'], r['n'])} | "
                     f"{quota(r['prime'], r['n'])} | {r['mrr']:.2f} |")
    testo += ["", "### Domande non trovate", ""]
    for r in ricerche:
        for d in r["dettagli"]:
            if not d["posizione"] or d["posizione"] > r["k"]:
                testo.append(f"- **{r['metodo']}, {r['riscrittura']}** {d['id']}: {d['domanda']} "
                             f"(attesi: {'; '.join(d['attesi'])}; posizione: {d['posizione'] or 'oltre 20'})")
    if righe:
        dentro = [r for r in righe if r["attesi"]]
        fuori = [r for r in righe if not r["attesi"]]
        testo += ["", f"## Risposte ({config.MODELLO_CHAT}, embedding {config.MODELLO_EMBEDDING})", "",
                  "| Misura | Risultato |", "|---|---|",
                  "| Cita almeno un articolo atteso | "
                  f"{quota(sum(bool(set(r['citate']) & set(r['attesi'])) for r in dentro), len(dentro))} |",
                  "| Contiene citazioni fuori dalle fonti fornite | "
                  f"{quota(sum(bool(r['inventate']) for r in righe), len(righe))} |",
                  "| Si astiene quando la risposta non c'è | "
                  f"{quota(sum(r['astenuta'] for r in fuori), len(fuori))} |",
                  "| Si astiene quando invece la risposta c'è | "
                  f"{quota(sum(r['astenuta'] for r in dentro), len(dentro))} |", "",
                  "Queste misure controllano le citazioni, non la correttezza giuridica: per quella "
                  "va compilato `giudizio_umano` in `risposte.jsonl`."]
    return "\n".join(testo) + "\n"


def salva_risultati(ricerche, righe=None, cartella=config.RISULTATI):
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / "rapporto.md").write_text(rapporto(ricerche, righe), encoding="utf-8")
    if righe:
        with open(cartella / "risposte.jsonl", "w", encoding="utf-8") as f:
            for r in righe:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return cartella / "rapporto.md"
