import json
import threading
from http.server import ThreadingHTTPServer

import numpy as np
import pytest
import requests

from assistente import (altre_fonti, classificatore, config, confronto, frammenti, registro, ricerca,
                        riordino, riscrittura, risposta, testi, web)
from assistente.testi import Articolo


def test_riscrittura_aggiunge_senza_togliere():
    testo = riscrittura.riscrivi("Che multa rischio?")
    assert testo.startswith("Che multa rischio?") and "sanzioni amministrative pecuniarie" in testo
    assert riscrittura.riscrivi("Che multa rischio?", "nessuna") == "Che multa rischio?"


def test_classificatore_non_dichiara_minimo_per_silenzio():
    r = classificatore.classifica("Uno strumento molto particolare che nessuna regola riconosce.")
    assert r.livello == "incerto"
    assert classificatore.da_risposte([]).livello == "minimo"


def test_classificatore_prevale_il_livello_piu_grave():
    r = classificatore.da_risposte(["interazione", "lavoro", "emozioni_lavoro"])
    assert r.livello == "vietato" and len(r.trovate) == 3
    with pytest.raises(ValueError):
        classificatore.da_risposte(["inventata"])


def test_classificatore_modello_scarta_prove_inventate(monkeypatch):
    descrizione = "Un software ordina i candidati per l'assunzione."
    monkeypatch.setattr(classificatore.ollama, "chat", lambda *a: json.dumps({"categorie": [
        {"id": "lavoro", "frase": "ordina i candidati"}, {"id": "contrasto", "frase": "usato dalla polizia locale"}]}))
    r = classificatore.classifica(descrizione, "modello")
    assert [c.id for c, _ in r.trovate] == ["lavoro"] and any("contrasto" in a.lower() for a in r.avvisi)


def test_confronto():
    a = [Articolo("X", "art. 1", "Oggetto", ["Si applica dal 2 agosto 2026 (1)."]), Articolo("X", "art. 2", "Fine", ["Testo."])]
    b = [Articolo("X", "art. 1", "Oggetto", ["Si applica dal 2 dicembre 2027."]), Articolo("X", "art. 1 bis", "Nuovo", ["Ciao."])]
    d = {x.rif: x for x in confronto.confronta(a, b)}
    assert "~~agosto" in d["art. 1"].testo and "**dicembre 2027.**" in d["art. 1"].testo
    assert d["art. 1 bis"].tipo == "aggiunto" and d["art. 2"].tipo == "soppresso"
    uguali = [Articolo("X", "art. 1", "Oggetto", ["L’uso è vietato , sempre ( 12 )"])]
    assert confronto.confronta(uguali, [Articolo("X", "art. 1", "Oggetto", ["L'uso è vietato, sempre."])]) == []


def test_altre_fonti(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ALTRE_FONTI", tmp_path)
    assert altre_fonti.carica() == []
    (tmp_path / "legge.txt").write_text(
        "Art. 1 (Oggetto)\n1. Le biciclette sono registrate\npresso il comune.\nArt. 2-ter\n(Sanzioni)\n"
        "1. Si applica l'articolo 5.\nArt. 9 del regolamento europeo resta fermo.\nArt. 3.\n1. Fine.", encoding="utf-8")
    (tmp_path / "guida.md").write_text("Una guida breve.", encoding="utf-8")
    (tmp_path / "fonti.json").write_text(json.dumps([
        {"file": "legge.txt", "nome": "Codice bici", "tipo": "legge"},
        {"file": "guida.md", "nome": "Guida bici", "tipo": "documento"}]), encoding="utf-8")
    parti = altre_fonti.carica()
    assert [(p.norma, p.rif) for p in parti] == [("Codice bici", "art. 1"), ("Codice bici", "art. 2 ter"),
                                                 ("Codice bici", "art. 3"), ("Guida bici", "parte 1")]
    assert parti[0].righe == ["1. Le biciclette sono registrate presso il comune."]
    assert parti[1].titolo == "Sanzioni"
    citate = risposta.estrai_citazioni("Vedi [Codice bici, art. 2-ter] e [Guida bici, parte 1].", ["Codice bici", "Guida bici"])
    assert citate == {"Codice bici, art. 2 ter", "Guida bici, parte 1"}


def test_registro_segnala_le_lacune():
    dati = {"titolare": {"nome": "Prova", "contatti": "prova@example.org"}, "trattamenti": [{
        "nome": "Iscrizioni", "finalita": "=1+1", "interessati": "bambini iscritti", "dati": "certificato medico",
        "destinatari": "nessuno", "trasferimenti": "Stati Uniti", "cancellazione": "quando non servono", "sicurezza": ""}]}
    avvisi = " ".join(registro.controlla(dati))
    for atteso in ("misure di sicurezza", "categorie particolari", "minori", "generico", "garanzie"):
        assert atteso in avvisi
    assert "**DA COMPLETARE**" in registro.in_markdown(dati)
    assert "'=1+1" in registro.in_csv(dati)
    dati["trattamenti"][0]["trasferimenti"] = "No"
    assert "garanzie" not in " ".join(registro.controlla(dati))


def test_riordino_si_attiva_solo_se_utile():
    pytest.importorskip("sklearn")
    temi = ["gatto", "cane", "pesce", "topo", "lupo", "orso", "volpe", "riccio", "cervo", "falco"]
    fr = [frammenti.Frammento("GDPR", f"art. {i}", t, f"{t} testo") for i, t in enumerate(temi, 1)]
    domande = [{"domanda": f"{t} {n}", "attesi": [f"GDPR, art. {i}"]} for i, t in enumerate(temi, 1) for n in range(3)]
    r = riordino.valuta(ricerca.Cercatore(fr), domande, "bm25", "nessuna")
    assert not r["utile"]  # la ricerca è già perfetta: niente da migliorare
    assert r["riordino"].applica("gatto", fr, {"vettoriale": np.ones(10)}, [1, 0]) == [1, 0]


@pytest.fixture
def sito(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "FRAMMENTI", tmp_path / "f.jsonl")
    monkeypatch.setattr(config, "RIORDINO", tmp_path / "r.joblib")
    frammenti.salva([frammenti.Frammento("GDPR", "art. 2", "Furto", "Il furto si denuncia.")], config.FRAMMENTI)
    server = ThreadingHTTPServer(("127.0.0.1", 0), web.Gestore)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_pagina_web(sito):
    assert "Assistente GDPR" in requests.get(sito, timeout=5).text
    r = requests.post(f"{sito}/api/chiedi", json={"domanda": "furto", "solo_ricerca": True}, timeout=5)
    assert r.json()["fonti"][0]["citazione"] == "GDPR, art. 2"
    r = requests.post(f"{sito}/api/semaforo", json={"testo": "corto"}, timeout=5)
    assert r.status_code == 400 and "Incolla" in r.json()["errore"]
    r = requests.post(f"{sito}/api/semaforo", json={"nome": "../../x.exe", "file": "AAAA"}, timeout=5)
    assert r.status_code == 400


def test_pagina_web_rifiuta_altri_siti(sito):
    assert requests.get(sito, headers={"Host": "altro.example"}, timeout=5).status_code == 403
    assert requests.post(f"{sito}/api/registro", data="{}", timeout=5).status_code == 403
