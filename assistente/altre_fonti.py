"""Aggiunge altri documenti: leggi italiane, linee guida, provvedimenti.

I file vanno in dati/altre_fonti/ insieme a un elenco, fonti.json:
[{"file": "codice_privacy.pdf", "nome": "Codice privacy", "tipo": "legge"},
 {"file": "linee_guida_consenso.pdf", "nome": "Linee guida consenso", "tipo": "documento"}]

"legge" viene divisa in articoli; "documento" si cita per pagina (PDF) o per parte (altri formati).
"""
import json
import re

from . import config, frammenti, testi

RE_ART = re.compile(rf"^Art(?:icolo|\.)\s*(\d+)(?:[\s-]*({'|'.join(testi.SUFFISSI)})\b)?\.?\s*(?:[-–—]\s*)?(?:\(([^)]*)\)?)?\.?\s*(.*)$")


def _righe_fisiche(percorso):
    """Nelle leggi conta l'inizio della riga, quindi qui i PDF non vengono ricomposti."""
    if percorso.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        return [" ".join(r.split()) for p in PdfReader(percorso).pages
                for r in (p.extract_text() or "").splitlines() if r.strip()]
    return testi.leggi_documento(percorso)


def articoli_di_legge(righe, nome):
    articoli, ultimo, attesa_titolo = [], (0, 0), False
    for riga in righe:
        m = RE_ART.match(riga)
        # Titolo di articolo solo se la riga finisce lì o prosegue con la rubrica fra parentesi:
        # "Art. 5 del regolamento..." a inizio riga è testo andato a capo.
        if m and (m[3] is not None or not m[4]):
            posizione = (int(m[1]), testi.SUFFISSI.index(m[2]) + 1 if m[2] else 0)
            if posizione > ultimo:
                ultimo = posizione
                rif = f"art. {m[1]}" + (f" {m[2]}" if m[2] else "")
                articoli.append(testi.Articolo(nome, rif, (m[3] or "").strip()))
                attesa_titolo = m[3] is None
                if m[4]:
                    articoli[-1].righe.append(m[4])
                continue
        if not articoli:
            continue
        a = articoli[-1]
        if attesa_titolo and riga.startswith("("):
            a.titolo = riga.strip("().")
        elif a.righe and not re.match(r"^(\d{1,3}(?:[\s-]\w+)?\.|[a-z]{1,2}(?:-\w+)?\))\s", riga) \
                and not a.righe[-1].endswith((".", ";", ":")):
            a.righe[-1] += " " + riga  # riga spezzata dall'impaginazione
        else:
            a.righe.append(riga)
        attesa_titolo = False
    return articoli


def _documento(percorso, nome):
    if percorso.suffix.lower() == ".pdf":
        parti = [(f"pag. {i}", righe) for i, righe in enumerate(testi.pagine_pdf(percorso), 1) if righe]
    else:
        pezzi = frammenti._impacchetta(testi.leggi_documento(percorso), 3000)
        parti = [(f"parte {i}", p.split("\n")) for i, p in enumerate(pezzi, 1)]
    return [testi.Articolo(nome, rif, nome, righe) for rif, righe in parti]


def carica():
    """Articoli di tutte le fonti aggiuntive; lista vuota se non ce ne sono."""
    elenco = config.ALTRE_FONTI / "fonti.json"
    if not elenco.exists():
        return []
    risultato, nomi = [], {n.nome.lower() for n in config.NORME}
    for fonte in json.loads(elenco.read_text(encoding="utf-8")):
        percorso, nome = config.ALTRE_FONTI / fonte["file"], fonte["nome"].strip()
        if nome.lower() in nomi or re.search(r"[\[\];]", nome):
            raise SystemExit(f"Nome di fonte ripetuto o non valido: {nome}")
        nomi.add(nome.lower())
        if fonte["tipo"] == "legge":
            articoli = articoli_di_legge(_righe_fisiche(percorso), nome)
        elif fonte["tipo"] == "documento":
            articoli = _documento(percorso, nome)
        else:
            raise SystemExit(f"{nome}: il tipo deve essere \"legge\" o \"documento\".")
        if not articoli:
            raise SystemExit(f"{nome}: nessun testo riconosciuto in {percorso.name}.")
        risultato += articoli
    return risultato
