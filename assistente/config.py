"""Impostazioni del progetto, tutte in un solo posto."""
import os
from dataclasses import dataclass
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
DATI = Path(os.environ.get("ASSISTENTE_DATI", RADICE / "dati"))
HTML = DATI / "html"
ALTRE_FONTI = DATI / "altre_fonti"
FRAMMENTI = DATI / "frammenti.jsonl"
VETTORI = DATI / "vettori.npz"
RIORDINO = DATI / "riordino.joblib"
DOMANDE = RADICE / "valutazione" / "domande.jsonl"
SISTEMI = RADICE / "valutazione" / "sistemi.jsonl"
INFORMATIVE = RADICE / "valutazione" / "informative"
RISULTATI = RADICE / "valutazione" / "risultati"

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
MODELLO_EMBEDDING = os.environ.get("MODELLO_EMBEDDING", "bge-m3")
MODELLO_CHAT = os.environ.get("MODELLO_CHAT", "gemma3:4b")

MAX_CARATTERI = 1200  # lunghezza indicativa di un frammento
K_FRAMMENTI = 6       # frammenti passati al modello


@dataclass(frozen=True)
class Norma:
    nome: str       # come viene citata
    celex: str      # identificativo EUR-Lex, versione compresa
    file: str
    articoli_minimi: int
    attesi: tuple   # riferimenti che devono esserci, per controllare l'estrazione

    @property
    def url(self):
        return f"https://eur-lex.europa.eu/legal-content/IT/TXT/HTML/?uri=CELEX:{self.celex}"


NORME = [
    # Versione consolidata: comprende le tre rettifiche pubblicate fra 2016 e 2021.
    Norma("GDPR", "02016R0679-20160504", "gdpr.html", 99, ("art. 1", "art. 33", "art. 99")),
    # Versione consolidata: comprende le modifiche del regolamento (UE) 2026/1744.
    Norma("AI Act", "02024R1689-20260727", "ai_act.html", 113,
          ("art. 4 bis", "art. 113", "allegato III")),
]

# Testo originale, usato solo dal comando `confronta`.
AI_ACT_2024 = Norma("AI Act", "32024R1689", "ai_act_2024.html", 113, ("art. 113", "allegato III"))
