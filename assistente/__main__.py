"""Punto di ingresso: `python -m assistente --help` elenca i comandi."""
import argparse
import json
from pathlib import Path

from . import (altre_fonti, classificatore, config, confronto, frammenti, registro, ricerca, riordino,
               riscrittura, risposta, semaforo, testi, valutazione)


def crea_cercatore(metodi, con_riordino=True):
    fr = frammenti.carica(config.FRAMMENTI)
    c = ricerca.Cercatore(fr) if set(metodi) == {"bm25"} else ricerca.Cercatore.con_vettori_salvati(fr)
    c.riordino = riordino.carica() if con_riordino else None
    return c


def _articoli(norma):
    percorso = config.HTML / norma.file
    if not percorso.exists():
        raise SystemExit(f"Manca {percorso}: esegui `python -m assistente scarica --precedenti`.")
    articoli = testi.estrai_articoli(percorso.read_text(encoding="utf-8", errors="replace"), norma.nome)
    try:
        testi.controlla(articoli, norma)
    except ValueError as errore:
        raise SystemExit(f"Testo incompleto o versione sbagliata. {errore}\nVersione richiesta: {norma.url}")
    return articoli


def scarica(a):
    for norma in config.NORME + ([config.AI_ACT_2024] if a.precedenti else []):
        print(testi.scarica(norma, a.forza))


def indicizza(a):
    articoli = [art for norma in config.NORME for art in _articoli(norma)] + altre_fonti.carica()
    tutti = [f for art in articoli for f in frammenti.dividi(art)]
    for nome in dict.fromkeys(art.norma for art in articoli):
        print(f"{nome}: {sum(x.norma == nome for x in articoli)} parti, {sum(f.norma == nome for f in tutti)} frammenti")
    frammenti.salva(tutti, config.FRAMMENTI)
    if config.RIORDINO.exists():
        config.RIORDINO.unlink()
        print("Il modello di riordino era legato al vecchio indice: rimosso.")
    if not a.senza_vettori:
        print(f"Calcolo gli embedding con {config.MODELLO_EMBEDDING}...")
        ricerca.salva_vettori(tutti)
    print("Indice pronto.")


def cerca(a):
    trovati = crea_cercatore([a.metodo]).cerca(a.domanda, metodo=a.metodo, riscrittura=a.riscrittura)
    for i, f in enumerate(trovati, 1):
        print(f"{i}. [{f.citazione}] {f.titolo}\n   {f.testo[:200]}...\n")


def chiedi(a):
    r = risposta.rispondi(a.domanda, crea_cercatore([a.metodo]), metodo=a.metodo, riscrittura=a.riscrittura)
    print(f"\n{r.testo}\n")
    if r.avviso:
        print(f"ATTENZIONE: {r.avviso}")
    print("Fonti consultate: " + "; ".join(dict.fromkeys(f.citazione for f in r.fonti)))
    print("Strumento di studio: non sostituisce il testo ufficiale né un parere legale.")


def valuta(a):
    domande = valutazione.carica_domande()
    c = crea_cercatore(a.metodi, con_riordino=False)
    ricerche = [valutazione.valuta_ricerca(c, [d for d in domande if d["gruppo"] == g], m, riscrittura=r)
                for g in ("sviluppo", "verifica") for m in a.metodi for r in a.riscritture]
    righe = None if a.solo_ricerca else valutazione.valuta_risposte(c, domande, a.metodi[-1])
    print(valutazione.salva_risultati(ricerche, righe).read_text(encoding="utf-8"))


def _mostra(testo, salva):
    print(testo)
    if salva:
        Path(salva).write_text(testo, encoding="utf-8")


def controlla_informativa(a):
    esiti = semaforo.analizza(semaforo.leggi(a.file), a.raccolta, a.metodo)
    _mostra(semaforo.rapporto(esiti, Path(a.file).name, a.raccolta, a.metodo), a.salva)


def classifica(a):
    if a.questionario:
        print("Rispondi s oppure n. Nel dubbio rispondi s: la categoria verrà segnalata da verificare.\n")
        ids = [c.id for c in classificatore.CATEGORIE
               if input(f"{c.nome} ({c.rif}). {c.domanda} (s/n) ").strip().lower().startswith("s")]
        r, metodo = classificatore.da_risposte(ids), "questionario"
    elif a.descrizione:
        try:
            r, metodo = classificatore.classifica(a.descrizione, a.metodo), a.metodo
        except ValueError as errore:
            raise SystemExit(str(errore))
    else:
        raise SystemExit("Scrivi una descrizione fra virgolette oppure usa --questionario.")
    _mostra(classificatore.rapporto(r, metodo), a.salva)


def valuta_strumenti(a):
    for gruppo in ("sviluppo", "verifica"):
        r = semaforo.valuta(config.INFORMATIVE, a.metodo, gruppo)
        print(f"\nSEMAFORO, metodo {a.metodo}, testi di {gruppo}: {r['voci']} voci")
        print(f"  colore esatto:       {valutazione.quota(r['uguali'], r['voci'])}")
        print(f"  problemi segnalati:  {valutazione.quota(r['segnalati'], r['con_problema'])}")
        print(f"  falsi allarmi:       {valutazione.quota(r['falsi_allarmi'], r['senza_problema'])}")
        for nome, voce, atteso, ottenuto in r["differenze"]:
            print(f"  - {nome}, {voce}: atteso {atteso}, ottenuto {ottenuto}")
        r = classificatore.valuta(config.SISTEMI, a.metodo, gruppo)
        print(f"\nCLASSIFICATORE, metodo {a.metodo}, descrizioni di {gruppo}: {r['n']}")
        print(f"  livello esatto:      {valutazione.quota(r['esatti'], r['n'])}")
        print(f"  non determinati:     {valutazione.quota(r['incerti'], r['n'])}")
        print(f"  livello sbagliato:   {valutazione.quota(len(r['sbagliati']), r['n'])}")
        for numero, atteso, ottenuto in r["sbagliati"]:
            print(f"  - {numero}: atteso {atteso}, ottenuto {ottenuto}")


def confronta(a):
    if a.vecchio and a.nuovo:
        leggi = lambda p: testi.estrai_articoli(Path(p).read_text(encoding="utf-8", errors="replace"), "Norma")
        vecchi, nuovi, nome, da, al = leggi(a.vecchio), leggi(a.nuovo), "Norma", a.vecchio, a.nuovo
        if not vecchi or not nuovi:
            raise SystemExit("In uno dei due file non ho riconosciuto articoli.")
    else:
        nuova = next(n for n in config.NORME if n.nome == "AI Act")
        vecchi, nuovi, nome = _articoli(config.AI_ACT_2024), _articoli(nuova), "AI Act"
        da, al = config.AI_ACT_2024.celex, nuova.celex
    _mostra(confronto.rapporto(confronto.confronta(vecchi, nuovi), nome, da, al), a.salva)


def fai_registro(a):
    dati = json.loads(Path(a.da).read_text(encoding="utf-8")) if a.da else registro.chiedi_da_terminale()
    _mostra(registro.in_markdown(dati), a.salva)
    if a.csv:
        Path(a.csv).write_text(registro.in_csv(dati), encoding="utf-8-sig", newline="")


def allena_riordino(a):
    r = riordino.valuta(crea_cercatore([a.metodo], con_riordino=False), valutazione.carica_domande(), a.metodo,
                        a.riscrittura)
    print(f"Modello: {r['modello']}, {r['n']} domande, validazione incrociata per domanda")
    print(f"  articolo giusto nei primi {config.K_FRAMMENTI}: {r['trovate_prima']} -> {r['trovate_dopo']}")
    print(f"  MRR: {r['mrr_prima']:.2f} -> {r['mrr_dopo']:.2f} "
          f"(differenza, IC 95%: da {r['differenza'][0]:+.2f} a {r['differenza'][1]:+.2f})")
    if r["utile"]:
        riordino.salva(r["riordino"])
        print("Miglioramento chiaro: il riordino è attivo dalle prossime ricerche.")
    else:
        config.RIORDINO.unlink(missing_ok=True)
        print("Nessun miglioramento dimostrato: il riordino NON viene attivato. Servono più domande.")


def web(a):
    from .web import avvia
    avvia(a.porta)


def main():
    p = argparse.ArgumentParser(prog="assistente", description="Strumenti locali su GDPR e AI Act")
    s = p.add_subparsers(required=True, metavar="comando")

    def comando(nome, funzione, aiuto):
        c = s.add_parser(nome, help=aiuto)
        c.set_defaults(funzione=funzione)
        return c

    c = comando("web", web, "apre tutti gli strumenti nel browser")
    c.add_argument("--porta", type=int, default=8000)
    c = comando("scarica", scarica, "scarica i testi da EUR-Lex")
    c.add_argument("--forza", action="store_true", help="scarica di nuovo anche se presenti")
    c.add_argument("--precedenti", action="store_true", help="anche l'AI Act del 2024, per `confronta`")
    c = comando("indicizza", indicizza, "crea frammenti ed embedding")
    c.add_argument("--senza-vettori", action="store_true", help="solo BM25, non serve Ollama")
    for nome, funzione, aiuto in (("cerca", cerca, "mostra i passaggi trovati"), ("chiedi", chiedi, "fai una domanda")):
        c = comando(nome, funzione, aiuto)
        c.add_argument("domanda")
        c.add_argument("--metodo", choices=ricerca.METODI, default="ibrida")
        c.add_argument("--riscrittura", choices=riscrittura.MODI, default="glossario")
    due_modi = {"choices": ("parole", "modello"), "default": "parole"}
    c = comando("semaforo", controlla_informativa, "controlla un'informativa (GDPR, articoli 13 e 14)")
    c.add_argument("file", help="informativa in .txt, .md, .html o .pdf")
    c.add_argument("--raccolta", choices=("diretta", "indiretta"), default="diretta",
                   help="diretta: dati chiesti alla persona (art. 13); indiretta: avuti da altri (art. 14)")
    c.add_argument("--metodo", **due_modi)
    c.add_argument("--salva", metavar="FILE")
    c = comando("classifica", classifica, "propone il livello di rischio di un sistema di IA")
    c.add_argument("descrizione", nargs="?")
    c.add_argument("--metodo", **due_modi)
    c.add_argument("--questionario", action="store_true", help="rispondi alle domande una per una")
    c.add_argument("--salva", metavar="FILE")
    c = comando("confronta", confronta, "mostra le differenze fra due versioni di una norma")
    c.add_argument("--vecchio", metavar="HTML")
    c.add_argument("--nuovo", metavar="HTML")
    c.add_argument("--salva", metavar="FILE")
    c = comando("registro", fai_registro, "prepara una bozza del registro dei trattamenti (articolo 30)")
    c.add_argument("--da", metavar="JSON", help="legge le risposte da un file invece di chiederle")
    c.add_argument("--salva", metavar="FILE")
    c.add_argument("--csv", metavar="FILE", help="salva anche in CSV, per Excel")
    c = comando("valuta", valuta, "misura ricerca e risposte")
    c.add_argument("--metodi", nargs="+", choices=ricerca.METODI, default=list(ricerca.METODI))
    c.add_argument("--riscritture", nargs="+", choices=riscrittura.MODI, default=["nessuna", "glossario"])
    c.add_argument("--solo-ricerca", action="store_true")
    c = comando("valuta-strumenti", valuta_strumenti, "misura semaforo e classificatore")
    c.add_argument("--metodo", **due_modi)
    c = comando("riordina", allena_riordino, "prova a migliorare la ricerca con XGBoost")
    c.add_argument("--metodo", choices=ricerca.METODI, default="ibrida")
    c.add_argument("--riscrittura", choices=riscrittura.MODI[:2], default="glossario")
    a = p.parse_args()
    a.funzione(a)


if __name__ == "__main__":
    main()
