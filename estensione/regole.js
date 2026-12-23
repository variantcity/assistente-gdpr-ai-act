// File generato da strumenti/esporta_regole.py: non modificarlo a mano.
globalThis.REGOLE_INFORMATIVA = {
 "voci": [
  {
   "id": "titolare",
   "nome": "Identità e contatti del titolare",
   "art13": "par. 1, lett. a)",
   "segnali": "titolare(?: del trattamento)?\\b|\\bs\\.?r\\.?l\\b|\\bs\\.?p\\.?a\\b|associazione|studio|chi siamo",
   "completa": "[\\w.+-]+@[\\w-]+\\.\\w+|\\b(?:via|viale|piazza|corso|largo|strada)\\s+[A-Z]|\\b(?:tel|telefono|numero)\\b\\D{0,5}\\d",
   "manca": "è indicato il nome ma non un recapito",
   "obbligo": "sempre"
  },
  {
   "id": "dpo",
   "nome": "Contatti del responsabile della protezione dei dati (DPO)",
   "art13": "par. 1, lett. b)",
   "segnali": "responsabile della protezione dei dati|\\bDPO\\b|\\bRPD\\b",
   "completa": "",
   "manca": "",
   "obbligo": "se applicabile"
  },
  {
   "id": "finalita",
   "nome": "Finalità del trattamento",
   "art13": "par. 1, lett. c)",
   "segnali": "finalità|\\bscop[oi]\\b|(?:trattiamo|usiamo|utilizziamo|trattati|usati|utilizzati|chiediamo)\\b.{0,80}\\bper\\b",
   "completa": "",
   "manca": "",
   "obbligo": "sempre"
  },
  {
   "id": "base_giuridica",
   "nome": "Base giuridica",
   "art13": "par. 1, lett. c)",
   "segnali": "base giuridica|esecuzione del contratto|obbligo (?:legale|di legge)|misure precontrattuali|articolo (?:6|9), paragrafo|(?:legittim[oi] interess[ei]|interess[ei] legittim[oi])|\\b(?:previo|tuo|suo|dato il|dando il|\\(|base al|base del|con il) ?consenso|consenso (?:dell'interessato|\\()",
   "completa": "base giuridica|contratt|obbligo (?:legale|di legge)|articolo (?:6|9), paragrafo|(?:legittim[oi] interess[ei]|interess[ei] legittim[oi])",
   "manca": "si parla di consenso solo per alcune finalità: indicare la base di tutte",
   "obbligo": "sempre"
  },
  {
   "id": "legittimi_interessi",
   "nome": "Legittimi interessi perseguiti",
   "art13": "par. 1, lett. d)",
   "segnali": "(?:legittim[oi] interess[ei]|interess[ei] legittim[oi])",
   "completa": "(?:legittim[oi] interess[ei]|interess[ei] legittim[oi]) (?:consist|a |al |alla |di |del(?!\\s+titolare)|perseguit)",
   "manca": "il legittimo interesse è citato ma non spiegato",
   "obbligo": "(?:legittim[oi] interess[ei]|interess[ei] legittim[oi])"
  },
  {
   "id": "destinatari",
   "nome": "Destinatari dei dati",
   "art13": "par. 1, lett. e)",
   "segnali": "destinatar|comunicat[ie] a|condivi(?:diamo|si|se)|chi altro",
   "completa": "",
   "manca": "",
   "obbligo": "se applicabile"
  },
  {
   "id": "trasferimenti",
   "nome": "Trasferimenti fuori dall'Unione",
   "art13": "par. 1, lett. f)",
   "segnali": "paes[ei] terz|extra.?(?:UE|SEE)|spazio economico europeo|stati uniti|\\bUSA\\b|fuori dall'unione",
   "completa": "adeguatezza|clausole (?:contrattuali )?(?:tipo|standard)|garanzie|non (?:sono|vengono|saranno) trasferit|norme vincolanti",
   "manca": "il trasferimento è citato senza le garanzie adottate",
   "obbligo": "se applicabile"
  },
  {
   "id": "conservazione",
   "nome": "Periodo di conservazione",
   "art13": "par. 2, lett. a)",
   "segnali": "conserv(?:a|ia|e|o)\\w*|cancellati (?:dopo|entro)|archivio|per quanto",
   "completa": "\\b(?:\\d+|un|due|tre|cinque|dieci) (?:or[ae]|giorn[oi]|mes[ei]|ann[oi])|fino a(?:l|lla)\\b",
   "manca": "manca una durata o un criterio per stabilirla",
   "obbligo": "sempre"
  },
  {
   "id": "diritti",
   "nome": "Diritti dell'interessato",
   "art13": "par. 2, lett. b)",
   "segnali": "\\bdiritti\\b|access\\w+ ai|rettific|cancellarl|portabilità",
   "completa": "",
   "manca": "",
   "obbligo": "sempre"
  },
  {
   "id": "revoca",
   "nome": "Revoca del consenso",
   "art13": "par. 2, lett. c)",
   "segnali": "revoc\\w+ (?:il |del )?consenso|ritirare il consenso",
   "completa": "",
   "manca": "",
   "obbligo": "\\b(?:previo|tuo|suo|dato il|dando il|\\(|base al|base del|con il) ?consenso|consenso (?:dell'interessato|\\()"
  },
  {
   "id": "reclamo",
   "nome": "Reclamo all'autorità di controllo",
   "art13": "par. 2, lett. d)",
   "segnali": "reclamo|rivolger\\w+ al garante",
   "completa": "",
   "manca": "",
   "obbligo": "sempre"
  },
  {
   "id": "obbligo_fornire",
   "nome": "Obbligo di fornire i dati e conseguenze",
   "art13": "par. 2, lett. e)",
   "segnali": "conferimento|mancata comunicazione|facoltativ|fornire i dati|se non (?:ci )?(?:dai|fornisc)",
   "completa": "senza (?:di essi|quest)|in mancanza|non (?:è|sarà) possibile|non (?:può|possiamo|potremo)|conseguenz|impossibil",
   "manca": "non si spiega che cosa succede se i dati non vengono forniti",
   "obbligo": "sempre"
  },
  {
   "id": "automatizzato",
   "nome": "Decisioni automatizzate e profilazione",
   "art13": "par. 2, lett. f)",
   "segnali": "automatizzat|profilazione|\\bprofilo\\b|algoritm|punteggio",
   "completa": "\\bnon\\b.{0,60}(?:automatizzat|profilazione)|logica|calcolat|criteri|sulla base di",
   "manca": "la profilazione è citata senza spiegare logica e conseguenze",
   "obbligo": "se applicabile"
  }
 ],
 "diritti": {
  "accesso": "access|acceder|vedere i dati",
  "rettifica": "rettific|corregge",
  "cancellazione": "cancella|elimina",
  "limitazione": "limitazion|limitare|sospender",
  "opposizione": "oppo(?:si|rs|rr|ng)|non vuoi più",
  "portabilità": "portabil|portarli|trasferirli a un altro"
 }
};
