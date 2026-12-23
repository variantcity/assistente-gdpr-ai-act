"""Avvicina la domanda al lessico della legge prima di cercare.

Chi chiede scrive "multa" o "DPO"; i regolamenti scrivono "sanzioni amministrative pecuniarie"
e "responsabile della protezione dei dati". I termini si AGGIUNGONO alla domanda: l'originale resta,
e al modello che risponde arriva sempre e solo la domanda originale.
"""
import re

from . import ollama

MODI = ("nessuna", "glossario", "modello")

GLOSSARIO = [
    (r"\bmult[ae]\b|sanzion|penal[ei]\b", "sanzioni amministrative pecuniarie"),
    (r"\bDPO\b|\bRPD\b", "responsabile della protezione dei dati"),
    (r"data breach|rubat|rubano|furto|hacker|attacco|fuga di dati|\bpers[oi] (?:i|dei) dati", "violazione dei dati personali"),
    (r"\bGarante\b|authority|autorità garante", "autorità di controllo"),
    (r"avvisar|segnalar|dire al|informare il", "notifica comunicazione"),
    (r"elimin|\bcancell|dimenticat|togliere i miei", "cancellazione diritto all'oblio"),
    (r"corregger|sbagliat|errat[oi]", "rettifica dati inesatti"),
    (r"passar\w+ a|trasferirli|concorrente|portar\w+ via|altro (?:servizio|gestore)", "portabilità dei dati formato strutturato"),
    (r"sapere (?:quali|cosa|che)|copia dei miei|vedere i miei", "diritto di accesso dell'interessato"),
    (r"pubblicità|spam|marketing|smett", "opposizione marketing diretto"),
    (r"\bminor[ei]\b|ragazz|bambin|figli[oa]|genitori", "consenso dei minori responsabilità genitoriale"),
    (r"ritirar|cambiare idea|togliere il consenso", "revoca del consenso"),
    (r"salute|sanitar|medic|clinic|pazient|malatti", "dati relativi alla salute categorie particolari"),
    (r"fornitore esterno|affidiamo|in appalto|consulente esterno|per conto", "responsabile del trattamento contratto"),
    (r"insieme|in due|congiunt", "contitolari del trattamento"),
    (r"\bUSA\b|Stati Uniti|\bCina\b|extra.?UE|fuori (?:dall'|dalla )?(?:Europa|UE|Unione)|estero", "trasferimento paesi terzi adeguatezza garanzie"),
    (r"telecamer|videosorveglian|larga scala", "valutazione d'impatto sulla protezione dei dati sorveglianza sistematica"),
    (r"algoritm|senza (?:che )?(?:nessuno|un umano)|automatic", "processo decisionale automatizzato profilazione"),
    (r"quanto tempo si possono|per quanto (?:tempo )?(?:si )?(?:tenere|conserva)", "limitazione della conservazione principi"),
    (r"informativa", "informazioni da fornire raccolti presso l'interessato"),
    (r"da un'altra società|lista di contatti|comprat\w+ (?:una lista|un elenco|dei contatti)", "dati non ottenuti presso l'interessato informazioni da fornire"),
    (r"risarci|danni?\b", "diritto al risarcimento responsabilità"),
    (r"reclamo|a chi mi rivolgo|lamentar|denunciar", "diritto di proporre reclamo autorità di controllo"),
    (r"cifratura|password|protegger|sicurezz", "sicurezza del trattamento misure tecniche e organizzative"),
    (r"basi? giuridic|posso trattare|quando è lecito", "liceità del trattamento"),
    (r"entro (?:quanto|quando)|quanto tempo ha", "termine senza ingiustificato ritardo"),
    (r"chatbot|assistente virtuale|parlo con", "sistemi di IA destinati a interagire con le persone fisiche trasparenza"),
    (r"deep.?fake|video fals|generat\w+ (?:da|con)", "contenuto generato o manipolato artificialmente trasparenza"),
    (r"curriculum|selezion|assun[tz]|candidat|colloqui", "occupazione assunzione selezione di persone fisiche"),
    (r"punteggio sociale|social scoring", "pratiche vietate punteggio sociale"),
    (r"emozion", "inferire le emozioni luogo di lavoro"),
    (r"chatGPT|modello linguistico|LLM|modello generico", "modelli di IA per finalità generali"),
    (r"formar[ei]|formato|formazione|corso", "alfabetizzazione in materia di IA personale"),
    (r"fermar|spegner|controllo umano|sorvegli", "sorveglianza umana"),
    (r"start-?up|sperimentar|ambiente controllato|sandbox", "spazi di sperimentazione normativa"),
    (r"da quando|entrat?a? in vigore|scadenz", "si applica a decorrere dal entrata in vigore"),
    (r"discriminazion|pregiudiz|\bbias\b", "distorsioni rilevamento e correzione"),
    (r"incident|malfunzionament", "comunicazione di incidenti gravi"),
    (r"spiegazion|perché l'algoritmo", "diritto alla spiegazione dei singoli processi decisionali"),
    (r"cosa si intende|che cos'è|definizion|significa", "definizioni si intende per"),
]

SISTEMA = """Traduci la domanda di un cittadino in parole chiave del GDPR e dell'AI Act.
Scrivi solo da 4 a 12 termini giuridici italiani usati nei regolamenti, separati da spazi.
Non rispondere alla domanda e non citare numeri di articolo."""


def riscrivi(domanda, modo="glossario"):
    """Restituisce il testo da cercare."""
    if modo == "nessuna":
        return domanda
    if modo == "glossario":
        aggiunte = [termini for modello, termini in GLOSSARIO if re.search(modello, domanda, re.IGNORECASE)]
        return " ".join([domanda, *aggiunte])
    if modo == "modello":
        return f"{domanda} {ollama.chat(SISTEMA, domanda)[:300]}"
    raise ValueError(f"modo sconosciuto: {modo}")
