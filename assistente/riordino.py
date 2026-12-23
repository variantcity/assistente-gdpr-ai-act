"""Riordina i risultati della ricerca con XGBoost.

Il modello impara, dalle domande di valutazione, quando un frammento è quello giusto. Le domande
sono poche: per questo si misura con validazione incrociata PER DOMANDA (i frammenti della stessa
domanda non stanno mai sia in addestramento sia in prova) e il modello si salva solo se il
miglioramento è chiaro. Altrimenti la ricerca resta com'è.
"""
import math

import numpy as np

from . import config
from .ricerca import parole

CANDIDATI = 30
NOMI = ["bm25", "bm25_relativo", "posizione", "similarita", "nel_titolo", "nel_testo", "lunghezza"]


def crea_modello():
    """XGBoost; se non è installato, l'equivalente di scikit-learn (utile per provare il codice)."""
    try:
        from xgboost import XGBClassifier
        return XGBClassifier(n_estimators=80, max_depth=3, learning_rate=0.1, subsample=0.8,
                             min_child_weight=3, reg_lambda=5, random_state=42, eval_metric="logloss")
    except ImportError:
        from sklearn.ensemble import HistGradientBoostingClassifier
        return HistGradientBoostingClassifier(max_iter=80, max_depth=3, learning_rate=0.1,
                                              min_samples_leaf=10, l2_regularization=5, random_state=42)


def caratteristiche(domanda, frammenti, punteggi, ordine):
    q = set(parole(domanda))
    bm25, vett = punteggi.get("bm25"), punteggi.get("vettoriale")
    massimo = max(float(bm25.max()), 1e-9) if bm25 is not None else 1
    righe = []
    for posizione, i in enumerate(ordine[:CANDIDATI]):
        f = frammenti[i]
        b = float(bm25[i]) if bm25 is not None else -1.0
        copertura = lambda t: len(q & set(parole(t))) / max(len(q), 1)
        righe.append([b, b / massimo, posizione, float(vett[i]) if vett is not None else -1.0,
                      copertura(f.titolo), copertura(f.testo), math.log(len(f.testo) + 1)])
    return np.array(righe, dtype=float).reshape(-1, len(NOMI))


class Riordino:
    def __init__(self, modello, metodo):
        self.modello, self.metodo = modello, metodo

    def applica(self, domanda, frammenti, punteggi, ordine):
        # Vale solo per il metodo di ricerca con cui è stato addestrato.
        atteso = {"bm25": {"bm25"}, "vettoriale": {"vettoriale"}, "ibrida": {"bm25", "vettoriale"}}[self.metodo]
        if set(punteggi) != atteso or len(ordine) < 2:
            return ordine
        p = self.modello.predict_proba(caratteristiche(domanda, frammenti, punteggi, ordine))[:, 1]
        return [ordine[i] for i in np.argsort(-p, kind="stable")] + list(ordine[CANDIDATI:])


def _reciproco(etichette):
    giuste = np.flatnonzero(etichette)
    return 1 / (giuste[0] + 1) if len(giuste) else 0.0


def valuta(cercatore, domande, metodo, riscrittura="glossario", gruppi=5, seme=42):
    """Confronta l'ordine di partenza con quello del modello su domande mai viste in addestramento."""
    casi = []
    for d in (d for d in domande if d["attesi"]):
        punteggi = cercatore.punteggi(d["domanda"], metodo, riscrittura)
        ordine = [int(i) for i in cercatore.ordina(punteggi)][:CANDIDATI]
        if ordine:
            y = np.array([cercatore.frammenti[i].citazione in d["attesi"] for i in ordine], dtype=int)
            casi.append((caratteristiche(d["domanda"], cercatore.frammenti, punteggi, ordine), y))
    rng = np.random.default_rng(seme)
    piega = rng.permutation(len(casi)) % gruppi
    prima, dopo = np.zeros(len(casi)), np.zeros(len(casi))
    primi_prima, primi_dopo = np.zeros(len(casi)), np.zeros(len(casi))
    for g in range(gruppi):
        addestra = [c for c, p in zip(casi, piega) if p != g]
        m = crea_modello().fit(np.vstack([x for x, _ in addestra]), np.concatenate([y for _, y in addestra]))
        for n in np.flatnonzero(piega == g):
            x, y = casi[n]
            nuovo = y[np.argsort(-m.predict_proba(x)[:, 1], kind="stable")]
            prima[n], dopo[n] = _reciproco(y), _reciproco(nuovo)
            k = config.K_FRAMMENTI
            primi_prima[n], primi_dopo[n] = y[:k].any(), nuovo[:k].any()
    differenza = dopo - prima
    campioni = rng.choice(differenza, size=(5000, len(differenza))).mean(axis=1)
    basso, alto = np.percentile(campioni, [2.5, 97.5])
    finale = crea_modello().fit(np.vstack([x for x, _ in casi]), np.concatenate([y for _, y in casi]))
    return {"modello": type(finale).__name__, "n": len(casi), "mrr_prima": prima.mean(), "mrr_dopo": dopo.mean(),
            "trovate_prima": int(primi_prima.sum()), "trovate_dopo": int(primi_dopo.sum()),
            "differenza": (basso, alto), "utile": bool(basso > 0), "riordino": Riordino(finale, metodo)}


def salva(riordino):
    import joblib
    joblib.dump({"modello": riordino.modello, "metodo": riordino.metodo}, config.RIORDINO)


def carica():
    if not config.RIORDINO.exists():
        return None
    import joblib
    return Riordino(**joblib.load(config.RIORDINO))
