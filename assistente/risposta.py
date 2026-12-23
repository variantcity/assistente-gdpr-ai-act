"""Genera la risposta e controlla che le citazioni esistano davvero nelle fonti fornite."""
import re
from dataclasses import dataclass

from . import config, ollama
from .testi import SUFFISSI

ASTENSIONE = "Non trovo la risposta nei testi forniti."

SISTEMA = f"""Rispondi in italiano a domande su GDPR, AI Act e protezione dei dati usando SOLO le fonti fornite.
Regole:
- Dopo ogni affermazione cita la fonte fra parentesi quadre, copiandone l'etichetta: \
[GDPR, art. 33] oppure [AI Act, allegato III].
- Non usare conoscenze esterne e non citare articoli che non sono fra le fonti.
- Riporta condizioni ed eccezioni importanti, con numeri e termini esatti.
- Se le fonti non contengono la risposta, scrivi soltanto: {ASTENSIONE}
- Massimo 150 parole."""

RE_RIFERIMENTO = (rf"(?:art(?:icolo|\.)?\s*(?P<numero>\d+)(?:[\s-]+(?P<suffisso>{'|'.join(SUFFISSI)})\b)?"
                  r"|allegato\s+(?P<allegato>[IVXL]+)\b|(?P<tipo>pag|parte)\.?\s*(?P<posto>\d+))")


@dataclass
class Risposta:
    testo: str
    fonti: list
    citate: set
    inventate: set

    @property
    def astenuta(self):
        return ASTENSIONE.rstrip(".").lower() in self.testo.lower() and not self.citate

    @property
    def verificata(self):
        """Vera se c'è almeno una citazione e tutte corrispondono a una fonte fornita."""
        return bool(self.citate) and not self.inventate

    @property
    def avviso(self):
        if self.inventate:
            return "cita riferimenti assenti dalle fonti: " + "; ".join(sorted(self.inventate))
        if not self.citate and not self.astenuta:
            return "risposta senza citazioni, da non considerare affidabile."
        return ""


def estrai_citazioni(testo, nomi=("GDPR", "AI Act")):
    """Trova le citazioni fra parentesi quadre, per esempio [GDPR, art. 33, par. 1]."""
    canonici = {n.lower(): n for n in nomi}
    alternative = "|".join(re.escape(n) for n in sorted(nomi, key=len, reverse=True))
    modello = re.compile(rf"(?P<norma>{alternative})\s*,?\s*{RE_RIFERIMENTO}", re.IGNORECASE)
    trovate = set()
    for parentesi in re.findall(r"\[([^\]]+)\]", testo):
        for m in modello.finditer(parentesi):
            if m["allegato"]:
                rif = f"allegato {m['allegato'].upper()}"
            elif m["tipo"]:
                rif = f"{'pag.' if m['tipo'].lower() == 'pag' else 'parte'} {m['posto']}"
            else:
                rif = f"art. {m['numero']}" + (f" {m['suffisso'].lower()}" if m["suffisso"] else "")
            trovate.add(f"{canonici[m['norma'].lower()]}, {rif}")
    return trovate


def componi(domanda, fonti):
    blocchi = "\n\n".join(f"[{f.citazione}] {f.titolo}\n{f.testo}" for f in fonti)
    return f"FONTI\n\n{blocchi}\n\nDOMANDA: {domanda}"


def rispondi(domanda, cercatore, metodo="ibrida", k=config.K_FRAMMENTI, riscrittura="glossario"):
    fonti = cercatore.cerca(domanda, k=k, metodo=metodo, riscrittura=riscrittura)
    testo = ollama.chat(SISTEMA, componi(domanda, fonti))
    citate = estrai_citazioni(testo, cercatore.nomi)
    return Risposta(testo, fonti, citate, citate - {f.citazione for f in fonti})
