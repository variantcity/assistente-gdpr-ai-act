"""Dai testi di EUR-Lex agli articoli.

L'estrazione si basa sulle righe di testo ("Articolo 33", "ALLEGATO III") e non
sulle classi CSS, perché l'HTML della Gazzetta ufficiale e quello delle versioni
consolidate hanno strutture diverse.
"""
import re
from dataclasses import dataclass, field
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from . import config

SUFFISSI = ["bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "nonies", "decies"]
_SUFF = "|".join(SUFFISSI)
_BLOCCHI = ["p", "div", "table", "tr", "td", "th", "li", "br", "hr", "h1", "h2", "h3", "h4", "h5"]

RE_ARTICOLO = re.compile(rf"^Articolo\s+(\d+)(?:\s+({_SUFF}))?$")
RE_ALLEGATO = re.compile(r"^ALLEGATO\s+([IVXL]+)$")
RE_PARTIZIONE = re.compile(r"^(?:TITOLO|CAPO|SEZIONE|Sezione)\s+(?:[IVXL]+|\d+)(?:\s+(?:%s))?$" % _SUFF)
RE_ELENCO = re.compile(
    rf"^(?:\(?\d{{1,3}}(?:\s(?:{_SUFF}))?[.)]|[a-z]{{1,2}}(?:\s(?:{_SUFF}))?\)|[ivx]+\)|[—–-])$")
RE_CHIUSURA = re.compile(r"^(?:Fatto a \w+|Il presente regolamento è obbligatorio in tutti i suoi elementi)")
# Le versioni consolidate segnalano le modifiche con simboli come "▼M1" e "►B ... ◄".
RE_MODIFICHE = re.compile(r"[▼►]\s*[A-Z]\d*\b|◄")


@dataclass
class Articolo:
    norma: str
    rif: str              # "art. 33", "art. 4 bis", "allegato III"
    titolo: str
    righe: list = field(default_factory=list)


def righe_da_html(html):
    """Testo dell'HTML, una riga per blocco, con i punti elenco uniti al loro testo."""
    zuppa = BeautifulSoup(html, "html.parser")
    for tag in zuppa(["script", "style", "nav", "head"]):
        tag.decompose()
    for tag in zuppa.find_all(_BLOCCHI):
        tag.insert_before("\n")
        tag.insert_after("\n")
        tag.insert(0, "\n")
        tag.append("\n")

    righe, in_attesa = [], ""
    for riga in zuppa.get_text().split("\n"):
        riga = " ".join(RE_MODIFICHE.sub(" ", riga).split())
        if not riga:
            continue
        if in_attesa:
            riga, in_attesa = f"{in_attesa} {riga}", ""
        if RE_ELENCO.match(riga):
            in_attesa = riga
        else:
            righe.append(riga)
    return righe


def pagine_pdf(percorso):
    """Testo di ogni pagina, con le righe spezzate riunite fino alla punteggiatura."""
    from pypdf import PdfReader
    pagine = []
    for pagina in PdfReader(percorso).pages:
        testo = pagina.extract_text() or ""
        blocchi = re.split(r"\n\s*\n|(?<=[.;:])\s*\n", testo)
        pagine.append([" ".join(b.split()) for b in blocchi if b.strip()])
    return pagine


def leggi_documento(percorso):
    """Righe di un documento .txt, .md, .html o .pdf."""
    percorso = Path(percorso)
    if not percorso.exists():
        raise SystemExit(f"File non trovato: {percorso}")
    tipo = percorso.suffix.lower()
    if tipo in (".html", ".htm"):
        return righe_da_html(percorso.read_text(encoding="utf-8", errors="replace"))
    if tipo == ".pdf":
        return [r for pagina in pagine_pdf(percorso) for r in pagina]
    if tipo in (".txt", ".md"):
        return [r.strip() for r in percorso.read_text(encoding="utf-8").splitlines() if r.strip()]
    raise SystemExit("Formati accettati: .txt, .md, .html, .pdf")


def estrai_articoli(html, norma):
    """Divide il testo in articoli e allegati; considerando e intestazioni restano fuori."""
    articoli, corrente, ultimo, nel_corpo = [], None, (0, 0), True
    for riga in righe_da_html(html):
        art, alleg = RE_ARTICOLO.match(riga), RE_ALLEGATO.match(riga)
        if art and nel_corpo:
            suffisso = SUFFISSI.index(art[2]) + 1 if art[2] else 0
            posizione = (int(art[1]), suffisso)
            # I numeri devono crescere: un "Articolo 5" fuori ordine è testo citato.
            if posizione > ultimo:
                ultimo = posizione
                rif = f"art. {art[1]}" + (f" {art[2]}" if art[2] else "")
                corrente = Articolo(norma, rif, "")
                articoli.append(corrente)
                continue
        if alleg and articoli:
            nel_corpo = False
            corrente = Articolo(norma, f"allegato {alleg[1]}", "")
            articoli.append(corrente)
            continue
        if corrente is None:
            continue
        if nel_corpo and (RE_PARTIZIONE.match(riga) or RE_CHIUSURA.match(riga)):
            corrente = None  # titolo del capo successivo o formula finale
        elif not corrente.titolo:
            corrente.titolo = riga
        else:
            corrente.righe.append(riga)
    return articoli


def controlla(articoli, norma):
    """Si ferma subito se l'estrazione è incompleta, invece di indicizzare testo mancante."""
    rif = {a.rif for a in articoli}
    numero = sum(r.startswith("art.") for r in rif)
    mancanti = [r for r in norma.attesi if r not in rif]
    vuoti = [a.rif for a in articoli if not a.righe]
    problemi = []
    if numero < norma.articoli_minimi:
        problemi.append(f"trovati {numero} articoli, ne servono almeno {norma.articoli_minimi}")
    if mancanti:
        problemi.append("mancano " + ", ".join(mancanti))
    if len(vuoti) > 3:
        problemi.append("senza testo: " + ", ".join(vuoti[:8]))
    if problemi:
        raise ValueError(f"{norma.nome}: " + "; ".join(problemi))
    return numero


def istruzioni(norma):
    return (f"  1. apri {norma.url}\n"
            f"  2. salva la pagina (Ctrl+S, solo HTML) come {config.HTML / norma.file}")


def scarica(norma, forza=False):
    """Scarica una norma. Se EUR-Lex non risponde con il testo, spiega come salvarla a mano."""
    percorso = config.HTML / norma.file
    if percorso.exists() and not forza:
        controlla(estrai_articoli(percorso.read_text(encoding="utf-8"), norma.nome), norma)
        return f"{norma.nome}: già presente e completo"
    try:
        r = requests.get(norma.url, timeout=60)
        r.raise_for_status()
        html = r.content.decode("utf-8", errors="replace")
        numero = controlla(estrai_articoli(html, norma.nome), norma)
    except (requests.RequestException, ValueError) as errore:
        raise SystemExit(f"Download automatico non riuscito ({errore}).\n"
                         f"Salva il testo a mano, poi ripeti il comando:\n{istruzioni(norma)}")
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(html, encoding="utf-8")
    return f"{norma.nome}: {numero} articoli salvati"
