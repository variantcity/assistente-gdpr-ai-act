"""Confronta due versioni della stessa norma, articolo per articolo."""
import re
from dataclasses import dataclass
from difflib import SequenceMatcher


@dataclass
class Differenza:
    rif: str
    titolo: str
    tipo: str     # "aggiunto", "soppresso", "modificato"
    testo: str    # con ~~tolto~~ e **aggiunto**


def _parole(articolo):
    testo = " ".join([articolo.titolo, *articolo.righe])
    testo = re.sub(r"\(\s*\d{1,3}\s*\)", " ", testo)  # rimandi alle note
    return testo.replace("’", "'").split()


def _chiave(parola):
    """Punteggiatura e maiuscole non contano come modifiche."""
    return re.sub(r"[^\w%]", "", parola.lower())


def _segna(vecchie, nuove, contesto):
    a, b = [_chiave(p) for p in vecchie], [_chiave(p) for p in nuove]
    pezzi, cambi = [], False
    operazioni = SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    for n, (op, i1, i2, j1, j2) in enumerate(operazioni):
        if op == "equal":
            parole = nuove[j1:j2]
            prima, dopo = n > 0, n < len(operazioni) - 1
            if len(parole) > 2 * contesto:
                parole = (parole[:contesto] if prima else []) + ["[...]"] + (parole[-contesto:] if dopo else [])
            pezzi.append(" ".join(parole))
            continue
        if any(a[i1:i2]):
            pezzi.append(f"~~{' '.join(vecchie[i1:i2])}~~")
            cambi = True
        if any(b[j1:j2]):
            pezzi.append(f"**{' '.join(nuove[j1:j2])}**")
            cambi = True
    return " ".join(p for p in pezzi if p) if cambi else ""


def confronta(vecchi, nuovi, contesto=12):
    prima, dopo = {a.rif: a for a in vecchi}, {a.rif: a for a in nuovi}
    risultato = []
    for a in nuovi:
        if a.rif not in prima:
            risultato.append(Differenza(a.rif, a.titolo, "aggiunto", " ".join(a.righe)[:400]))
            continue
        segnato = _segna(_parole(prima[a.rif]), _parole(a), contesto)
        if segnato:
            risultato.append(Differenza(a.rif, a.titolo, "modificato", segnato))
    risultato += [Differenza(a.rif, a.titolo, "soppresso", "") for a in vecchi if a.rif not in dopo]
    return risultato


def rapporto(differenze, nome, vecchia, nuova):
    conta = {t: sum(d.tipo == t for d in differenze) for t in ("aggiunto", "modificato", "soppresso")}
    righe = [f"# {nome}: cosa è cambiato", "", f"Da {vecchia} a {nuova}.", "",
             f"Aggiunti: {conta['aggiunto']}. Modificati: {conta['modificato']}. Soppressi: {conta['soppresso']}.", "",
             "Legenda: ~~testo tolto~~, **testo aggiunto**.", ""]
    for d in differenze:
        righe += [f"## {d.rif[0].upper()}{d.rif[1:]} ({d.tipo})", "", f"*{d.titolo}*", "", d.testo, ""]
    return "\n".join(righe)
