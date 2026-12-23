"""Pagina web locale con tutti gli strumenti. Usa solo la libreria standard.

Risponde soltanto a questo computer: ascolta su 127.0.0.1, controlla l'intestazione Host e accetta
solo JSON, così un altro sito aperto nel browser non può interrogarla.
"""
import base64
import json
import tempfile
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import classificatore, config, registro, risposta, semaforo

PAGINA = Path(__file__).with_name("pagina.html")
MASSIMO = 15 * 1024 * 1024


def _fonti(elenco):
    return [{"citazione": f.citazione, "titolo": f.titolo, "testo": f.testo} for f in elenco]


def api_chiedi(d):
    from .__main__ import crea_cercatore
    domanda = str(d.get("domanda", "")).strip()[:1000]
    if not domanda:
        raise ValueError("Scrivi una domanda.")
    if d.get("solo_ricerca"):
        fonti = crea_cercatore(["bm25"]).cerca(domanda, metodo="bm25", riscrittura="glossario")
        return {"fonti": _fonti(fonti)}
    r = risposta.rispondi(domanda, crea_cercatore(["ibrida"]))
    return {"testo": r.testo, "avviso": r.avviso, "fonti": _fonti(r.fonti)}


def api_semaforo(d):
    raccolta = "indiretta" if d.get("raccolta") == "indiretta" else "diretta"
    metodo = "modello" if d.get("metodo") == "modello" else "parole"
    if d.get("file"):
        tipo = Path(str(d.get("nome", ""))).suffix.lower()
        if tipo not in (".txt", ".md", ".html", ".htm", ".pdf"):
            raise ValueError("Formati accettati: .txt, .md, .html, .pdf")
        with tempfile.TemporaryDirectory() as cartella:
            percorso = Path(cartella) / f"informativa{tipo}"
            percorso.write_bytes(base64.b64decode(d["file"]))
            righe = semaforo.leggi(percorso)
    else:
        righe = [r.strip() for r in str(d.get("testo", "")).splitlines() if r.strip()]
        if sum(map(len, righe)) < 100:
            raise ValueError("Incolla il testo dell'informativa oppure scegli un file.")
    esiti = semaforo.analizza(righe, raccolta, metodo)
    articolo = "13" if raccolta == "diretta" else "14"
    return {"esiti": [{"colore": e.colore, "voce": e.voce.nome, "motivo": e.motivo, "frase": e.frase,
                       "rif": f"art. {articolo}, {e.voce.art13 if articolo == '13' else e.voce.art14}"}
                      for e in esiti]}


def api_categorie(_):
    return {"categorie": [{"id": c.id, "nome": c.nome, "livello": c.livello, "rif": c.rif, "domanda": c.domanda}
                          for c in classificatore.CATEGORIE]}


def api_classifica(d):
    if d.get("risposte") is not None:
        r = classificatore.da_risposte(d["risposte"])
    else:
        r = classificatore.classifica(str(d.get("descrizione", ""))[:5000],
                                      "modello" if d.get("metodo") == "modello" else "parole")
    return {"livello": r.livello, "nome": classificatore.NOMI[r.livello], "avvisi": r.avvisi,
            "trovate": [{"id": c.id, "frase": f} for c, f in r.trovate]}


def api_registro(d):
    return {"markdown": registro.in_markdown(d), "csv": registro.in_csv(d), "avvisi": registro.controlla(d)}


API = {"/api/chiedi": api_chiedi, "/api/semaforo": api_semaforo, "/api/categorie": api_categorie,
       "/api/classifica": api_classifica, "/api/registro": api_registro}


class Gestore(BaseHTTPRequestHandler):
    def _invia(self, stato, corpo, tipo):
        self.send_response(stato)
        self.send_header("Content-Type", f"{tipo}; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(corpo)

    def _json(self, stato, dati):
        self._invia(stato, json.dumps(dati, ensure_ascii=False).encode("utf-8"), "application/json")

    def _locale(self):
        return self.headers.get("Host", "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost")

    def do_GET(self):
        if not self._locale():
            return self._json(403, {"errore": "Accesso consentito solo da questo computer."})
        if self.path == "/favicon.ico":
            return self._invia(200, b"", "image/x-icon")
        if self.path != "/":
            return self._json(404, {"errore": "Pagina non trovata."})
        self._invia(200, PAGINA.read_bytes(), "text/html")

    def do_POST(self):
        lunghezza = int(self.headers.get("Content-Length") or 0)
        if not self._locale() or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self._json(403, {"errore": "Richiesta non consentita."})
        if lunghezza > MASSIMO:
            self.close_connection = True
            return self._json(413, {"errore": "File troppo grande (massimo circa 10 MB)."})
        if self.path not in API:
            return self._json(404, {"errore": "Comando sconosciuto."})
        try:
            self._json(200, API[self.path](json.loads(self.rfile.read(lunghezza))))
        except (SystemExit, ValueError) as errore:  # errori con un messaggio già comprensibile
            self._json(400, {"errore": str(errore)})
        except Exception as errore:
            self.log_error("%r", errore)
            self._json(500, {"errore": "Errore imprevisto: i dettagli sono nel terminale."})

    def log_message(self, formato, *argomenti):
        pass  # le domande non finiscono nel registro del terminale

    def log_error(self, formato, *argomenti):
        print("Errore:", formato % argomenti)


def avvia(porta, apri=True):
    server = ThreadingHTTPServer(("127.0.0.1", porta), Gestore)
    indirizzo = f"http://127.0.0.1:{server.server_port}"
    print(f"Pagina disponibile su {indirizzo} (Ctrl+C per chiudere). Modello: {config.MODELLO_CHAT}")
    if apri:
        webbrowser.open(indirizzo)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nChiuso.")
