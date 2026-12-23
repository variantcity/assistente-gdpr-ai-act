"""Prova l'estensione in un vero Chromium, su siti finti serviti dal test."""
import json
import shutil
import sys
from pathlib import Path

import pytest

from assistente import config, semaforo

RADICE = Path(__file__).resolve().parent.parent
ESTENSIONE = RADICE / "estensione"
sys.path.insert(0, str(RADICE / "strumenti"))
import esporta_regole  # noqa: E402

PRIVACY = '<footer><a href="/privacy">Informativa privacy</a></footer>'
GA = '<script src="https://www.google-analytics.com/analytics.js"></script><script>document.cookie="_ga=GA1.1.1.1"</script>'
FISSO = 'style="position:fixed;bottom:0;left:0;right:0;background:#eee;padding:20px"'
MODULO = '<form action="/invia"><label>E-mail <input type="email" name="email"></label>{}<button>Invia</button></form>'


def banner(comandi):
    return (f'<div {FISSO}><p>Usiamo i cookie per statistiche e pubblicità personalizzata.</p>{comandi}</div>')


SITI = {
    "https://cattivo.example/": "<h1>Negozio</h1>" + GA + MODULO.format(
        '<label><input type="checkbox" name="news" checked> Voglio offerte commerciali</label>')
    + banner('<label><input type="checkbox" checked> Pubblicità</label><button>Accetta tutti</button>'),
    "https://buono.example/": "<h1>Negozio</h1>" + MODULO.format('<a href="/privacy">Privacy</a>') + PRIVACY
    + banner('<label><input type="checkbox" checked disabled> Necessari</label><button>Accetta</button><button>Rifiuta</button>'),
    "https://conlax.example/": "<h1>Blog</h1>" + PRIVACY + banner('<button aria-label="Chiudi">×</button><button>Accetto</button>'),
    "https://ombra.example/": "<h1>Blog</h1>" + PRIVACY + """<div id="usercentrics-root"></div><script>
      document.getElementById('usercentrics-root').attachShadow({mode:'open'}).innerHTML =
      '<div style="position:fixed;bottom:0;padding:20px"><p>Usiamo i cookie</p><button>Accetta tutto</button><button>Continua senza accettare</button></div>'</script>""",
    "http://inchiaro.example/": '<form><label>E-mail <input name="email"></label><label>Password <input type="password"></label><button>Entra</button></form>' + PRIVACY,
    "https://accettato.example/": "<h1>Notizie</h1>" + GA + PRIVACY,
    "https://senzacookie.example/": '<h1>Blog</h1><script>new Image().src="https://www.google-analytics.com/g/collect?gcs=G100"</script>'
    + PRIVACY + banner("<button>Accetta</button><button>Rifiuta tutti</button>"),
    "https://ricette.example/": "<h1>Ricette</h1><div class='testo'><p>I cookies al cioccolato della nonna: burro, zucchero, farina e gocce di cioccolato.</p>"
    "<button>Stampa</button></div><form><input type='search' name='q'></form>",
    "https://english.example/": "<h1>Shop</h1>" + PRIVACY + '<div role="dialog"><p>We use cookies to personalise ads.</p><button>Accept all</button></div>',
    "https://scelta.example/": "<h1>Blog</h1>" + PRIVACY + '<div id="b" ' + FISSO + """><p>Usiamo i cookie per pubblicità.</p><button>Rifiuta</button>
      <button onclick="document.getElementById('b').remove();const s=document.createElement('script');s.src='https://static.hotjar.com/x.js';document.head.append(s)">Accetta</button></div>""",
    "https://ostile.example/": "<h1>Blog</h1>" + GA + """<a href="javascript:alert(1)">privacy</a>""",
    "https://violato.example/": "<h1>Forum</h1>",
}


def test_regole_allineate_a_python():
    assert (ESTENSIONE / "regole.js").read_text(encoding="utf-8") == esporta_regole.contenuto(), \
        "esegui: python strumenti/esporta_regole.py"


def test_permessi_minimi():
    m = json.loads((ESTENSIONE / "manifest.json").read_text(encoding="utf-8"))
    assert m["permissions"] == ["activeTab", "scripting", "storage"]
    assert "host_permissions" not in m and "content_scripts" not in m


@pytest.fixture(scope="module")
def browser(tmp_path_factory):
    api = pytest.importorskip("playwright.sync_api")
    cartella = tmp_path_factory.mktemp("estensione") / "copia"
    shutil.copytree(ESTENSIONE, cartella)
    # Nei test non si può premere "Consenti" nella finestra di Chrome: il permesso è già dato.
    m = json.loads((cartella / "manifest.json").read_text(encoding="utf-8"))
    m["host_permissions"] = m.pop("optional_host_permissions")
    (cartella / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    with api.sync_playwright() as p:
        try:
            c = p.chromium.launch_persistent_context(
                str(tmp_path_factory.mktemp("profilo")), channel="chromium", headless=True,
                args=[f"--disable-extensions-except={cartella}", f"--load-extension={cartella}"])
        except api.Error as errore:
            pytest.skip(f"Chromium non disponibile: {str(errore)[:80]}")

        def servi(route):
            url = route.request.url
            if url in SITI:
                route.fulfill(content_type="text/html; charset=utf-8", body=f"<!DOCTYPE html><title>Prova</title>{SITI[url]}")
            elif url.startswith("https://informativa.example/"):
                testo = (config.INFORMATIVE / url.rsplit("=", 1)[1]).read_text(encoding="utf-8")
                righe = "".join(f"<p>{r}</p>" for r in testo.splitlines() if r.strip())
                route.fulfill(content_type="text/html; charset=utf-8", body=f"<!DOCTYPE html><title>Informativa privacy</title><main>{righe}</main>")
            else:
                route.fulfill(content_type="text/javascript", body="")
        c.route(lambda url: url.startswith("http"), servi)
        sfondo = c.service_workers[0] if c.service_workers else c.wait_for_event("serviceworker")
        yield c, sfondo
        c.close()


def attendi(finestra):
    for _ in range(100):
        if not finestra.inner_text("#sintesi").startswith("Controllo"):
            return
        finestra.wait_for_timeout(50)
    raise AssertionError("la finestra non ha completato il controllo")


def esamina(browser, url, prima=None):
    """Apre il sito, poi la finestra dell'estensione, e restituisce i titoli per livello."""
    c, sfondo = browser
    pagina = c.new_page()
    pagina.goto(url)
    pagina.wait_for_timeout(200)
    scheda = sfondo.evaluate("async (u) => (await chrome.tabs.query({})).find((t) => t.url === u).id", pagina.url)
    finestra = c.new_page()
    finestra.goto(f"chrome-extension://{sfondo.url.split('/')[2]}/finestra.html?scheda={scheda}")
    attendi(finestra)
    if prima:
        prima(pagina)
        pagina.wait_for_timeout(300)
        finestra.reload()
        attendi(finestra)
    articoli = finestra.eval_on_selector_all("article", "a => a.map(x => [x.querySelector('.livello').textContent, x.querySelector('h2').textContent])")
    testo = finestra.inner_text("body")
    finestra.close()
    pagina.close()
    return {t: livello for livello, t in articoli}, testo


PROBABILE, CONTROLLA = "Problema probabile", "Da controllare"


@pytest.mark.parametrize("url, attesi", [
    ("https://cattivo.example/", {"Tracker attivi prima della tua scelta": PROBABILE, "Il banner non mostra come rifiutare": PROBABILE,
                                  "Consensi già selezionati nel banner": PROBABILE, "Consenso al marketing già selezionato": PROBABILE,
                                  "Informativa privacy non trovata": CONTROLLA}),
    ("https://buono.example/", {}),
    ("https://conlax.example/", {}),
    ("https://ombra.example/", {}),
    ("http://inchiaro.example/", {"Dati inviati senza cifratura": PROBABILE}),
    ("https://accettato.example/", {"Tracker attivi e nessun banner visibile": CONTROLLA}),
    ("https://senzacookie.example/", {"Dati inviati a Google prima della scelta": CONTROLLA}),
    ("https://ricette.example/", {}),
    ("https://english.example/", {"Il banner non mostra come rifiutare": PROBABILE}),
])
def test_siti(browser, url, attesi):
    assert esamina(browser, url)[0] == attesi

# Siti di verifica: scritti dopo le regole, con soluzioni diverse, senza adattare le regole.
VERIFICA = {
    "https://v1.example/": ("<header class='cookie-strip'><span>Per offrirti il meglio utilizziamo cookies di profilazione.</span>"
                            "<a href='#'>Proseguo e accetto</a> <a href='#'>Impostazioni</a></header>" + PRIVACY,
                            {"Il banner non mostra come rifiutare": PROBABILE}),
    "https://v2.example/": (PRIVACY + banner("<a href='#'>Continua senza accettare →</a><button>Personalizza</button><button>Accetta e chiudi</button>"), {}),
    "https://v3.example/": (PRIVACY + banner("<div role='button'>No, grazie</div><div role='button'>Sì, va bene</div>"), {}),
    "https://v4.example/": ("<form><input name='nome_completo' placeholder='Come ti chiami?'><input name='recapito' placeholder='Dove ti scriviamo?'>"
                            "<label><input type='checkbox' required> Ho letto <a href='/note'>come usiamo i tuoi dati</a></label></form>", {}),
    "https://v5.example/": ("<form><label>Il tuo indirizzo di posta <input type='email'></label><label><input type='checkbox' checked>"
                            " Tienimi al corrente di sconti e iniziative</label></form>" + PRIVACY,
                            {"Consenso al marketing già selezionato": PROBABILE, "Informativa non richiamata nel modulo": "Informazione"}),
    "https://v6.example/": ("<img src='https://www.facebook.com/tr?id=1&ev=PageView'>" + PRIVACY
                            + banner("<button>Accetta tutti i cookie</button><button>Usa solo i cookie necessari</button>"),
                            {"Tracker attivi prima della tua scelta": PROBABILE}),
    "https://v7.example/": (PRIVACY + "<iframe srcdoc=\"<p>Usiamo i cookie</p><button>Accetta</button>\" style='position:fixed;bottom:0'></iframe>",
                            {"Il banner non mostra come rifiutare": PROBABILE}),
    "https://v8.example/": ("<article><h1>Come rifiutare i cookie</h1><p>Molti siti mostrano un banner dei cookie poco chiaro.</p>"
                            "<button>Condividi</button></article>" + PRIVACY, {}),
    "https://v9.example/": ("<form action='http://posta.example/iscriviti'><input type='email' placeholder='E-mail'><button>Iscriviti</button></form>" + PRIVACY,
                            {"Dati inviati senza cifratura": PROBABILE, "Informativa non richiamata nel modulo": "Informazione"}),
    "https://v10.example/": ("<form><input type='text' name='username'><input type='password'></form>" + PRIVACY, {}),
}
SITI.update({u: html for u, (html, _) in VERIFICA.items()})
# Banner con parole insolite o dentro un iframe, casella e link descritti in modo diverso dal solito.
ERRORI_NOTI = {f"https://v{n}.example/" for n in (1, 4, 5, 7)}


@pytest.mark.parametrize("url", VERIFICA)
def test_siti_di_verifica(browser, url):
    if url in ERRORI_NOTI:
        pytest.xfail("errore noto, descritto nel README")
    assert esamina(browser, url)[0] == VERIFICA[url][1]


def test_tracker_dopo_il_consenso_non_sono_un_problema(browser):
    titoli, _ = esamina(browser, "https://scelta.example/", prima=lambda p: p.click("text=Accetta"))
    assert "Tracker attivi prima della tua scelta" not in titoli


def test_link_pericoloso_ignorato(browser):
    titoli, _ = esamina(browser, "https://ostile.example/")
    assert "Informativa privacy non trovata" in titoli


def test_data_breach_noto(browser):
    browser[1].evaluate("""chrome.storage.local.set({breach: {aggiornato: 0, siti: {'violato.example': [{data: '2020-05-01'}]}}})""")
    titoli, testo = esamina(browser, "https://violato.example/")
    assert titoli == {"Il sito ha avuto un data breach noto": "Informazione"} and "01/05/2020" in testo


def test_stesse_risposte_del_semaforo_python(browser):
    c, _ = browser
    pagina = c.new_page()
    pagina.goto("https://violato.example/")
    for nome in ("regole.js", "tracker.js", "analisi.js"):
        pagina.evaluate((ESTENSIONE / nome).read_text(encoding="utf-8"))
    for percorso in sorted(config.INFORMATIVE.glob("*.txt")):
        righe = semaforo.leggi(percorso)
        python = {e.voce.id: e.colore for e in semaforo.analizza(righe)}
        js = pagina.evaluate("r => Object.fromEntries(SemaforoPrivacy.esaminaInformativa(r).map(v => [v.id, v.colore]))", righe)
        assert js == python, percorso.name
    pagina.close()


def test_pagina_informativa(browser):
    titoli, testo = esamina(browser, "https://informativa.example/privacy?f=04_marketing_dati_acquistati.txt")
    assert titoli == {"Informativa forse incompleta": CONTROLLA} and "reclamo" in testo


def test_controllo_automatico_aggiorna_icona(browser):
    c, sfondo = browser
    sfondo.evaluate("chrome.storage.local.set({automatico: true})")
    sfondo.evaluate("""async () => { for (let i = 0; i < 40; i++) {
        if ((await chrome.scripting.getRegisteredContentScripts()).length) return; await new Promise(r => setTimeout(r, 50)); } throw new Error('non registrato') }""")
    pagina = c.new_page()
    pagina.goto("https://cattivo.example/")
    pagina.wait_for_timeout(2000)
    numero = sfondo.evaluate("async () => { const t = (await chrome.tabs.query({})).find(t => t.url?.includes('cattivo')); return chrome.action.getBadgeText({tabId: t.id}) }")
    assert numero == "5"
    pagina.close()
    sfondo.evaluate("chrome.storage.local.set({automatico: false})")
