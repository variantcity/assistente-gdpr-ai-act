# Assistente GDPR e AI Act

Strumenti in italiano per orientarsi fra GDPR e AI Act. Tutto gira in locale con [Ollama](https://ollama.com): domande e documenti non lasciano il computer.

![Controllo di un'informativa](docs/semaforo.png)

| Strumento | Cosa fa | Serve Ollama? |
|---|---|---|
| **Domande** | Risponde citando gli articoli e segnala le citazioni che non sono nelle fonti | Sì (no per la sola ricerca) |
| **Semaforo** | Controlla se un'informativa contiene le informazioni degli articoli 13 e 14 del GDPR | Facoltativo |
| **Classificatore** | Propone il livello di rischio di un sistema di IA e chiede conferma con un questionario | Facoltativo |
| **Registro** | Prepara una bozza del registro dei trattamenti (articolo 30) e indica le lacune | No |
| **Confronto** | Mostra cosa è cambiato fra due versioni di una norma | No |
| **Estensione per Chrome** | Segnala possibili problemi con GDPR e cookie nel sito che stai visitando | No |

## Avvio

Servono Python 3.10+ e, per le risposte, Ollama con indicativamente 8 GB di RAM.

```bash
pip install -r requirements.txt
ollama pull bge-m3
ollama pull gemma3:4b

python -m assistente scarica      # testi ufficiali da EUR-Lex
python -m assistente indicizza
python -m assistente web          # apre la pagina nel browser
```

Se EUR-Lex rifiuta il download automatico, `scarica` indica quali pagine salvare dal browser. Senza Ollama: `indicizza --senza-vettori`; restano disponibili la ricerca per parole e gli altri strumenti.

<details><summary>Tutti i comandi</summary>

```bash
python -m assistente chiedi "Entro quanto tempo devo notificare un data breach?"
python -m assistente cerca "data breach" --metodo bm25
python -m assistente semaforo informativa.pdf [--raccolta indiretta] [--metodo modello]
python -m assistente classifica "Un software ordina i candidati" [--metodo modello]
python -m assistente classifica --questionario
python -m assistente registro --salva registro.md --csv registro.csv
python -m assistente scarica --precedenti
python -m assistente confronta --salva differenze.md
python -m assistente valuta
python -m assistente valuta-strumenti [--metodo modello]
python -m assistente riordina      # richiede requirements-riordino.txt
```

Altri modelli: variabili `MODELLO_CHAT` e `MODELLO_EMBEDDING`.
</details>

## Come funziona

```mermaid
flowchart LR
    A[Testi EUR-Lex e altre fonti] --> B[Articoli] --> C[Frammenti]
    Q[Domanda] --> R[Riscrittura]
    C --> D[BM25: parole]
    C --> E[Embedding: significato]
    R --> D
    R --> E
    D --> F[Fusione]
    E --> F
    F --> G[Modello locale] --> H[Controllo citazioni]
```

Tre scelte di progetto:

1. **Il modello deve portare le prove.** Cita gli articoli o copia la frase del documento. Se la prova non esiste, compare un avviso.
2. **L'incertezza si vede.** Se il classificatore non riconosce nulla, scrive "non determinato", mai "rischio minimo".
3. **La decisione è di una persona.** Il livello di rischio si calcola dalle risposte al questionario, non dal suggerimento automatico.

### Aggiungere altre fonti

Si mettono i file in `dati/altre_fonti/` con un elenco `fonti.json`, poi si ripete `indicizza`:

```json
[
  {"file": "codice_privacy.pdf", "nome": "Codice privacy", "tipo": "legge"},
  {"file": "linee_guida_consenso.pdf", "nome": "Linee guida consenso", "tipo": "documento"}
]
```

Le leggi vengono citate per articolo, gli altri documenti per pagina. I file non sono inclusi nel repository.

## Estensione per Chrome: Semaforo privacy

<img src="docs/estensione.png" alt="La finestra dell'estensione con quattro problemi probabili" width="300">

### Installazione

1. Apri `chrome://extensions` e attiva **Modalità sviluppatore**.
2. Premi **Carica estensione non pacchettizzata** e scegli la cartella `estensione`.
3. Apri un sito e clicca sull'icona. Per il controllo automatico, attiva **Controlla ogni sito che visito**.

Funziona anche in Edge e negli altri browser basati su Chromium. Per provare un sito come alla prima visita usa una finestra in incognito, dopo aver consentito l'estensione in incognito dalle sue impostazioni.

### Cosa controlla

| Segnale | Riferimento |
|---|---|
| Tracker attivi mentre il banner chiede ancora il consenso | Codice privacy, art. 122; linee guida cookie del Garante (2021) |
| Banner senza rifiuto né X per chiudere | come sopra |
| Consensi già selezionati nel banner o nei moduli | GDPR, art. 4, n. 11, e considerando 32 |
| Moduli che inviano dati senza cifratura | GDPR, art. 32 |
| Informativa assente o lontana dal modulo | GDPR, artt. 12 e 13 |
| Voci mancanti nella pagina dell'informativa (stesse regole del semaforo) | GDPR, art. 13 |
| Data breach già noti del sito, da [Have I Been Pwned](https://haveibeenpwned.com) (CC BY 4.0) | GDPR, artt. 33 e 34 |

### Privacy dell'estensione

- Senza il controllo automatico legge solo la pagina su cui clicchi. L'accesso a tutti i siti è facoltativo e si revoca.
- Non legge ciò che scrivi nei moduli né il valore dei cookie, e non salva i siti visitati.
- L'unica richiesta in rete è l'elenco completo dei data breach, scaricato quando premi il pulsante. Il confronto avviene nel browser.

### Quanto è affidabile

Su 10 siti finti scritti dopo le regole, la valutazione è giusta in 6: tre volte sfugge un problema, una volta c'è un falso allarme. Gli errori noti sono in `tests/test_estensione.py`. **Non è ancora stata misurata su siti reali.**

Segnala indizi, non violazioni: dall'esterno non si vedono contratti, basi giuridiche o misure interne. Un sito senza segnalazioni non è per forza in regola. Non vede i banner dentro un iframe e riconosce solo i tracker in `estensione/tracker.js`.

Le regole dell'informativa sono scritte una volta sola, in Python: `python strumenti/esporta_regole.py` le porta nell'estensione, e un test verifica che diano le stesse risposte.

## Risultati

Ogni prova ha due gruppi: **sviluppo**, scritto insieme alle regole, e **verifica**, aggiunto dopo con parole diverse e senza adattare le regole. Conta il secondo.

| Prova (senza modello di IA) | Sviluppo | Verifica |
|---|---|---|
| Ricerca BM25: articolo giusto nei primi 6 | 20/45 (44%) | 8/24 (33%) |
| BM25 con glossario | 40/45 (89%) | **8/24 (33%)** |
| Semaforo a parole: colore esatto | 78/79 (99%) | **21/40 (52%)** |
| Classificatore a parole: livello esatto | 11/14 | **0/14** (14 non determinati, 0 sbagliati) |

**Le regole scritte a mano sembrano ottime sui testi con cui sono nate e cedono su quelli nuovi.** Valutarle solo sui primi avrebbe dato un'idea sbagliata. È il motivo per cui il progetto prevede ricerca per significato, modello locale e questionario.

**Il riordino automatico non aiuta, per ora.** Un modello di gradient boosting che riordina i risultati li peggiora: su 69 domande, senza glossario e in validazione incrociata, gli articoli trovati scendono da 28 a 22. Le domande sono troppo poche. Il comando `riordina` ripete la prova con XGBoost e attiva il modello solo se il miglioramento è dimostrato.

Misure provvisorie: la ricerca è stata provata su una copia non ufficiale dei testi, con l'AI Act del 2024 (per questo manca la domanda sull'articolo 4 bis), e il riordino con l'equivalente di scikit-learn al posto di XGBoost.

**Da misurare con Ollama:** ricerca vettoriale e ibrida, risposte, semaforo e classificatore con `--metodo modello`. I comandi `valuta` e `valuta-strumenti` producono i numeri.

## Versione delle norme

| Norma | Versione |
|---|---|
| GDPR, regolamento (UE) 2016/679 | consolidata, CELEX 02016R0679-20160504 |
| AI Act, regolamento (UE) 2024/1689 | consolidata al 27 luglio 2026, CELEX 02024R1689-20260727 |

L'AI Act comprende le modifiche del regolamento (UE) 2026/1744: nuovi divieti, articolo 4 bis e rinvio degli obblighi per l'alto rischio. Il programma si ferma se trova il testo del 2024.

**Da aggiornare:** il regolamento Omnibus IV, approvato dal Consiglio l'11 dicembre 2026, cambia l'articolo 30 del GDPR. Quando uscirà la nuova versione consolidata va cambiato il codice CELEX in `assistente/config.py`.

## Limiti

- Non è consulenza legale. Fanno fede solo i testi pubblicati nella Gazzetta ufficiale dell'Unione europea.
- Il controllo delle citazioni verifica che l'articolo fosse fra le fonti, non che la frase lo interpreti bene.
- Il semaforo verifica che le informazioni ci siano, non che siano vere o chiare. Le regole a parole possono accontentarsi di un titolo.
- Il registro copre l'articolo 30, paragrafo 1 (titolari), non il paragrafo 2 (responsabili).
- Domande ed esempi sono pochi e scritti da chi ha sviluppato il progetto.
- La pagina web è pensata per un solo computer: non va pubblicata su un server così com'è.

## Test

`python -m pytest`: usano testi inventati e un finto server Ollama, quindi non servono né rete né modelli. Le prove dell'estensione richiedono anche `pip install playwright` e `playwright install chromium`; senza, vengono saltate.

---

Sviluppato da Matteo Petracca con l'assistenza di Claude.
