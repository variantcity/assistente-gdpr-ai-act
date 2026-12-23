"""Ricerca dei frammenti: per parole (BM25), per significato (embedding) e ibrida."""
import math
import re
import unicodedata
from collections import Counter, defaultdict

import numpy as np

from . import config, ollama
from .riscrittura import riscrivi

METODI = ("bm25", "vettoriale", "ibrida")

VUOTE = set("""a ad ai al alla alle allo anche che chi ci col come con cui da dai dal dalla dalle dallo
degli dei del dell della delle dello di e ed gli ha hanno ho i il in io la le lo loro ma me mi mia mie
miei mio ne nei nel nell nella nelle nello non o per piu quale quali quando quanto se si sono su sua
sue sui sul sulla sulle suo suoi ti tra fra un una uno e' c l d all un dall sull cosa questo questa
essere viene stato stata""".split())


def parole(testo):
    """Minuscole, senza accenti né parole vuote, con la vocale finale tolta (dato/dati -> dat)."""
    testo = unicodedata.normalize("NFKD", testo.lower())
    testo = "".join(c for c in testo if not unicodedata.combining(c))
    risultato = []
    for p in re.findall(r"[a-z0-9]+", testo):
        if p in VUOTE:
            continue
        risultato.append(p.rstrip("aeiou") if len(p) > 3 and len(p.rstrip("aeiou")) > 2 else p)
    return risultato


class BM25:
    """BM25 classico, con i parametri abituali (nessuna messa a punto sulle domande di prova)."""

    def __init__(self, testi, k1=1.5, b=0.75):
        documenti = [Counter(parole(t)) for t in testi]
        lunghezze = np.array([sum(d.values()) for d in documenti], dtype=float)
        self.n = len(documenti)
        self.norma = k1 * (1 - b + b * lunghezze / lunghezze.mean())
        self.k1 = k1
        self.indice = defaultdict(list)
        for i, d in enumerate(documenti):
            for parola, volte in d.items():
                self.indice[parola].append((i, volte))

    def punteggi(self, domanda):
        s = np.zeros(self.n)
        for parola in set(parole(domanda)):
            presenti = self.indice.get(parola, [])
            idf = math.log(1 + (self.n - len(presenti) + 0.5) / (len(presenti) + 0.5))
            for i, volte in presenti:
                s[i] += idf * volte * (self.k1 + 1) / (volte + self.norma[i])
        return s


def _normalizza(v):
    v = np.asarray(v, dtype=np.float32)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def fondi(classifiche, k=60):
    """Reciprocal Rank Fusion: somma 1/(k + posizione), senza confrontare scale diverse."""
    punti = defaultdict(float)
    for classifica in classifiche:
        for posizione, i in enumerate(classifica, start=1):
            punti[i] += 1 / (k + posizione)
    return sorted(punti, key=lambda i: -punti[i])


class Cercatore:
    def __init__(self, frammenti, vettori=None, riordino=None):
        self.frammenti = frammenti
        self.nomi = sorted({f.norma for f in frammenti})
        self.bm25 = BM25([f.testo_completo for f in frammenti])
        self.vettori = vettori
        self.riordino = riordino

    @classmethod
    def con_vettori_salvati(cls, frammenti):
        if not config.VETTORI.exists():
            raise SystemExit("Vettori non trovati: esegui `python -m assistente indicizza`, "
                             "oppure usa `--metodo bm25` che non richiede Ollama.")
        archivio = np.load(config.VETTORI)
        if str(archivio["modello"]) != config.MODELLO_EMBEDDING or len(archivio["v"]) != len(frammenti):
            raise SystemExit("I vettori non corrispondono all'indice o al modello: ripeti `indicizza`.")
        return cls(frammenti, archivio["v"])

    def punteggi(self, domanda, metodo="ibrida", riscrittura="nessuna"):
        """Punteggi per ogni frammento: {"bm25": ..., "vettoriale": ...} secondo il metodo."""
        if metodo not in METODI:
            raise ValueError(f"metodo sconosciuto: {metodo}")
        testo = riscrivi(domanda, riscrittura)
        risultato = {}
        if metodo in ("bm25", "ibrida"):
            risultato["bm25"] = self.bm25.punteggi(testo)
        if metodo in ("vettoriale", "ibrida"):
            risultato["vettoriale"] = self.vettori @ _normalizza(ollama.embedding([testo])[0])
        return risultato

    @staticmethod
    def ordina(punteggi, massimo=50):
        classifiche = []
        for nome, s in punteggi.items():
            ordine = np.argsort(-s, kind="stable")[:massimo].tolist()
            classifiche.append([i for i in ordine if s[i] > 0] if nome == "bm25" else ordine)
        return classifiche[0] if len(classifiche) == 1 else fondi(classifiche)

    def cerca(self, domanda, k=config.K_FRAMMENTI, metodo="ibrida", riscrittura="nessuna"):
        punteggi = self.punteggi(domanda, metodo, riscrittura)
        ordine = self.ordina(punteggi)
        if self.riordino:
            ordine = self.riordino.applica(domanda, self.frammenti, punteggi, ordine)
        return [self.frammenti[int(i)] for i in ordine[:k]]


def calcola_vettori(frammenti):
    return _normalizza(ollama.embedding([f.testo_completo for f in frammenti]))


def salva_vettori(frammenti):
    np.savez_compressed(config.VETTORI, v=calcola_vettori(frammenti), modello=config.MODELLO_EMBEDDING)
