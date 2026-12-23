import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from assistente import config, frammenti, ricerca, risposta, semaforo, testi, valutazione

# Testi inventati, con la stessa struttura delle pagine di EUR-Lex.
GAZZETTA = """
<html><head><title>x</title></head><body><nav><a>Articolo 9</a></nav>
<p>considerando quanto segue:</p><table><tr><td><p>(1)</p></td><td><p>Un considerando.</p></td></tr></table>
<p>CAPO I</p><p>Disposizioni generali</p>
<p>Articolo&nbsp;1</p><p>Oggetto</p><p>1.&nbsp;&nbsp;&nbsp;Il registro delle biciclette è pubblico.</p>
<p>2. Il registro contiene:</p>
<table><tr><td><p>a)</p></td><td><p>il numero di telaio;</p></td></tr>
<tr><td><p>b)</p></td><td><p>il colore <a href="#n">(<span>1</span>)</a>.</p></td></tr></table>
<p>CAPO II</p><p>Furti</p>
<p>Articolo 2</p><p>Denuncia di furto</p><p>Il furto è denunciato entro 48 ore.</p>
<p>Articolo 1</p><p>testo citato fuori ordine</p>
<p>Fatto a Bruxelles, il 1° gennaio</p><p>Il presidente</p></body></html>"""

CONSOLIDATA = """
<div><p>Articolo 4</p><div><p>Formazione</p></div>
<p><a href="#">▼M1</a> <a href="#"><span></span></a></p>
<div><span>1.&nbsp;</span><div>Il personale è formato.</div></div></div>
<div><p>Articolo 4 bis</p><p>Dati particolari</p>
<div><span>1 ter.</span><div><p>Si applica quanto segue:</p><div><span>b bis)</span><div><p>►M1 prima condizione ◄;</p></div></div></div></div></div>
<p>ALLEGATO III</p><p>Sistemi elencati</p><div><span>1.</span><div>Biometria</div></div>"""


def test_estrae_articoli_dalla_gazzetta():
    art = testi.estrai_articoli(GAZZETTA, "GDPR")
    assert [a.rif for a in art] == ["art. 1", "art. 2"]
    assert art[0].titolo == "Oggetto"
    assert art[0].righe == ["1. Il registro delle biciclette è pubblico.", "2. Il registro contiene:",
                            "a) il numero di telaio;", "b) il colore (1)."]
    assert not any("presidente" in r or "Furti" in r for a in art for r in a.righe)


def test_estrae_versione_consolidata():
    art = testi.estrai_articoli(CONSOLIDATA, "AI Act")
    assert [a.rif for a in art] == ["art. 4", "art. 4 bis", "allegato III"]
    assert art[0].righe == ["1. Il personale è formato."]
    assert art[1].righe == ["1 ter. Si applica quanto segue:", "b bis) prima condizione ;"]
    assert art[2].titolo == "Sistemi elencati"


def test_estrazione_incompleta_si_ferma():
    with pytest.raises(ValueError, match="ne servono almeno 99"):
        testi.controlla(testi.estrai_articoli(GAZZETTA, "GDPR"), config.NORME[0])


def test_paragrafo_lungo_ripete_introduzione():
    righe = ["1. È vietato quanto segue:"] + [f"{c}) " + "parola " * 20 for c in "abcdef"]
    pezzi = frammenti.dividi(testi.Articolo("AI Act", "art. 5", "Divieti", righe), massimo=400)
    assert len(pezzi) > 1
    assert all(p.testo.startswith("1. È vietato quanto segue:") for p in pezzi)
    unito = "\n".join(p.testo for p in pezzi)
    assert all(f"\n{c}) " in unito for c in "abcdef")


def test_parole_normalizza_accenti_apostrofi_e_plurali():
    assert ricerca.parole("L'attività dei dati") == ricerca.parole("attivita dato")


def test_bm25_e_fusione():
    b = ricerca.BM25(["gatto nero", "cane bianco", "cane nero che corre"])
    assert b.punteggi("cani bianchi").argmax() == 1
    assert ricerca.fondi([[0, 1, 2], [1, 2, 0]])[0] == 1


def test_citazioni():
    t = ("Entro 72 ore [GDPR, art. 33, par. 1]. Vedi [AI Act, articolo 4 bis; AI Act, allegato III] "
         "e art. 99 senza parentesi [nota].")
    assert risposta.estrai_citazioni(t) == {"GDPR, art. 33", "AI Act, art. 4 bis", "AI Act, allegato III"}


def test_wilson():
    basso, alto = valutazione.intervallo_wilson(8, 10)
    assert basso == pytest.approx(0.490, abs=0.001) and alto == pytest.approx(0.943, abs=0.001)


def test_domande_ben_formate():
    d = valutazione.carica_domande()
    assert len({x["id"] for x in d}) == len(d)
    for x in d:
        for atteso in x["attesi"]:
            assert risposta.estrai_citazioni(f"[{atteso}]") == {atteso}


@pytest.fixture
def finto_ollama(monkeypatch):
    """Server locale con le stesse risposte JSON di Ollama, per provare tutto il percorso."""
    stato = {"risposta": "Entro 48 ore [GDPR, art. 2].", "richieste": []}

    class Gestore(BaseHTTPRequestHandler):
        def do_POST(self):
            dati = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            stato["richieste"].append(dati)
            if self.path == "/api/embed":
                corpo = {"embeddings": [[t.lower().count("furt"), t.lower().count("registr"), 0.1]
                                        for t in dati["input"]]}
            else:
                corpo = {"message": {"role": "assistant", "content": stato["risposta"]}}
            uscita = json.dumps(corpo).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(uscita)))
            self.end_headers()
            self.wfile.write(uscita)

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Gestore)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(config, "OLLAMA_URL", f"http://127.0.0.1:{server.server_port}")
    yield stato
    server.shutdown()


def test_percorso_completo(finto_ollama, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "VETTORI", tmp_path / "v.npz")
    fr = [f for a in testi.estrai_articoli(GAZZETTA, "GDPR") for f in frammenti.dividi(a)]
    frammenti.salva(fr, tmp_path / "f.jsonl")
    fr = frammenti.carica(tmp_path / "f.jsonl")
    ricerca.salva_vettori(fr)
    cercatore = ricerca.Cercatore.con_vettori_salvati(fr)

    r = risposta.rispondi("Quando denuncio il furto?", cercatore)
    assert r.fonti[0].rif == "art. 2" and r.verificata
    assert "denunciato entro 48 ore" in finto_ollama["richieste"][-1]["messages"][1]["content"]

    finto_ollama["risposta"] = "Lo dice la legge [GDPR, art. 77]."
    r = risposta.rispondi("Quando denuncio il furto?", cercatore)
    assert r.inventate == {"GDPR, art. 77"} and not r.verificata

    finto_ollama["risposta"] = risposta.ASTENSIONE
    assert risposta.rispondi("Che tempo fa?", cercatore).astenuta

    domande = [{"id": "a", "domanda": "furto", "attesi": ["GDPR, art. 2"]},
               {"id": "b", "domanda": "meteo", "attesi": []}]
    ricerche = [valutazione.valuta_ricerca(cercatore, domande, m) for m in ricerca.METODI]
    righe = valutazione.valuta_risposte(cercatore, domande, avanzamento=lambda _: None)
    percorso = valutazione.salva_risultati(ricerche, righe, tmp_path / "ris")
    assert "| Si astiene quando la risposta non c'è | 1/1" in percorso.read_text(encoding="utf-8")


def test_atteso_inesistente_segnalato():
    c = ricerca.Cercatore([frammenti.Frammento("GDPR", "art. 1", "t", "testo")])
    with pytest.raises(ValueError, match="non esiste"):
        valutazione.valuta_ricerca(c, [{"id": "x", "domanda": "q", "attesi": ["GDPR, art. 500"]}], "bm25")


def test_semaforo_a_parole():
    esiti = semaforo.analizza(semaforo.leggi(config.INFORMATIVE / "02_negozio_online.txt"))
    per_voce = {e.voce.id: e for e in esiti}
    assert per_voce["revoca"].colore == "rosso"        # c'è il consenso, quindi la revoca serve
    assert per_voce["dpo"].colore == "grigio"          # serve solo in certi casi
    assert per_voce["diritti"].motivo == "non risultano: rettifica, limitazione, opposizione, portabilità"
    assert "fonte" not in per_voce                     # voce del solo articolo 14


def test_semaforo_articolo_14():
    righe = semaforo.leggi(config.INFORMATIVE / "04_marketing_dati_acquistati.txt")
    voci = {e.voce.id for e in semaforo.analizza(righe, "indiretta")}
    assert {"fonte", "categorie"} <= voci and "obbligo_fornire" not in voci


def test_frasi_non_spezza_le_sigle():
    testo = "Titolare è Esempio S.r.l. Milano, tel. 011 000. Conserviamo i dati per 24 mesi. Fine."
    assert semaforo.frasi([testo]) == [
        "Titolare è Esempio S.r.l. Milano, tel. 011 000.", "Conserviamo i dati per 24 mesi.", "Fine."]


def test_semaforo_scarta_frasi_inventate(finto_ollama):
    righe = semaforo.leggi(config.INFORMATIVE / "02_negozio_online.txt")
    vera = "Conserviamo i dati per il tempo strettamente necessario."
    finto_ollama["risposta"] = json.dumps({"esito": "parziale", "frase": vera, "motivo": "generico"})
    assert all(e.frase == vera and e.colore == "giallo" for e in semaforo.analizza(righe, metodo="modello"))
    assert finto_ollama["richieste"][-1]["format"] == semaforo.SCHEMA

    finto_ollama["risposta"] = json.dumps(
        {"esito": "presente", "frase": "I dati sono conservati per 24 mesi.", "motivo": "c'è"})
    esiti = semaforo.analizza(righe, metodo="modello")
    assert all(e.colore == "giallo" and "da verificare" in e.motivo for e in esiti)

    finto_ollama["risposta"] = "non è JSON"
    assert all(e.colore == "giallo" for e in semaforo.analizza(righe, metodo="modello"))


def test_attesi_del_semaforo_completi():
    for gruppo in ("sviluppo", "verifica"):
        r = semaforo.valuta(config.INFORMATIVE, "parole", gruppo)
        assert r["voci"] == r["con_problema"] + r["senza_problema"] > 0
