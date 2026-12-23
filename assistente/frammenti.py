"""Divide gli articoli in frammenti rispettando la struttura della norma."""
import json
import re
from dataclasses import asdict, dataclass

from . import config
from .testi import SUFFISSI

RE_PARAGRAFO = re.compile(rf"^\d{{1,3}}(?:\s(?:{'|'.join(SUFFISSI)}))?\.\s")


@dataclass
class Frammento:
    norma: str
    rif: str
    titolo: str
    testo: str

    @property
    def citazione(self):
        return f"{self.norma}, {self.rif}"

    @property
    def testo_completo(self):
        """Norma, articolo e titolo fanno parte del testo cercato: danno contesto al frammento."""
        return f"{self.citazione} — {self.titolo}\n{self.testo}"


def _impacchetta(righe, massimo, introduzione=""):
    pezzi, attuale = [], []
    for riga in righe:
        lunghezza = len(introduzione) + sum(len(r) + 1 for r in attuale) + len(riga)
        if attuale and lunghezza > massimo:
            pezzi.append(attuale)
            attuale = [introduzione] if introduzione else []
        attuale.append(riga)
    if attuale:
        pezzi.append(attuale)
    return ["\n".join(p) for p in pezzi]


def dividi(articolo, massimo=config.MAX_CARATTERI):
    """Un frammento contiene uno o più paragrafi interi.

    Un paragrafo troppo lungo viene spezzato fra una lettera e l'altra, ripetendo la
    frase introduttiva: "c) ..." da sola non si capirebbe.
    """
    paragrafi = []
    for riga in articolo.righe:
        if RE_PARAGRAFO.match(riga) or not paragrafi:
            paragrafi.append([riga])
        else:
            paragrafi[-1].append(riga)

    testi, gruppo = [], ""
    for paragrafo in paragrafi:
        testo = "\n".join(paragrafo)
        if gruppo and len(gruppo) + len(testo) > massimo:
            testi.append(gruppo)
            gruppo = ""
        if len(testo) <= massimo:
            gruppo = f"{gruppo}\n{testo}" if gruppo else testo
            continue
        prima = paragrafo[0]
        introduzione = prima if prima.endswith(":") and len(prima) < massimo / 2 else ""
        testi.extend(_impacchetta(paragrafo, massimo, introduzione))
    if gruppo:
        testi.append(gruppo)
    return [Frammento(articolo.norma, articolo.rif, articolo.titolo, t) for t in testi]


def salva(frammenti, percorso):
    percorso.parent.mkdir(parents=True, exist_ok=True)
    with open(percorso, "w", encoding="utf-8") as f:
        for fr in frammenti:
            f.write(json.dumps(asdict(fr), ensure_ascii=False) + "\n")


def carica(percorso):
    if not percorso.exists():
        raise SystemExit("Indice non trovato: esegui prima `python -m assistente indicizza`.")
    with open(percorso, encoding="utf-8") as f:
        return [Frammento(**json.loads(riga)) for riga in f]
