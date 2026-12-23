"""Client minimo per Ollama: tutto resta sul computer, nessun servizio esterno."""
import requests

from . import config


def _chiama(percorso, dati, timeout):
    try:
        r = requests.post(f"{config.OLLAMA_URL}{percorso}", json=dati, timeout=timeout)
    except requests.ConnectionError:
        raise SystemExit(f"Ollama non risponde su {config.OLLAMA_URL}. Avvialo con `ollama serve`.")
    if r.status_code == 404:
        raise SystemExit(f"Modello non trovato: esegui `ollama pull {dati['model']}`.")
    r.raise_for_status()
    return r.json()


def embedding(testi, lotto=16):
    vettori = []
    for i in range(0, len(testi), lotto):
        risposta = _chiama("/api/embed", {"model": config.MODELLO_EMBEDDING,
                                          "input": testi[i:i + lotto]}, timeout=600)
        vettori.extend(risposta["embeddings"])
    return vettori


def chat(sistema, utente, formato=None):
    """Con `formato` (uno schema JSON) Ollama obbliga il modello a rispettare quella struttura."""
    dati = {
        "model": config.MODELLO_CHAT,
        "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": utente}],
        "stream": False,
        # num_ctx esplicito: con un contesto troppo corto le fonti verrebbero tagliate.
        "options": {"temperature": 0, "seed": 42, "num_ctx": 8192},
    }
    if formato:
        dati["format"] = formato
    risposta = _chiama("/api/chat", dati, timeout=900)
    return risposta["message"]["content"].strip()
