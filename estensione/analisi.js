// Regole dell'estensione. Qui si leggono solo struttura e testo della pagina:
// mai ciò che scrivi nei moduli, mai il valore dei cookie.
(() => {
  const VISIBILE_MIN = 8;
  const normale = (t) => (t || "").replace(/\s+/g, " ").trim();

  function visibile(e) {
    const r = e.getBoundingClientRect();
    if (r.width < VISIBILE_MIN || r.height < VISIBILE_MIN) return false;
    const s = getComputedStyle(e);
    return s.visibility !== "hidden" && s.display !== "none" && Number(s.opacity) > 0.05;
  }

  // Cerca anche dentro gli shadow DOM aperti, usati da alcuni banner.
  function cerca(selettore, radice = document) {
    const trovati = [...radice.querySelectorAll(selettore)];
    for (const e of radice.querySelectorAll("*")) if (e.shadowRoot) trovati.push(...cerca(selettore, e.shadowRoot));
    return trovati;
  }

  // ---------- Banner dei cookie ----------
  const BANNER_NOTI = "#onetrust-banner-sdk,#CybotCookiebotDialog,#iubenda-cs-banner,#didomi-notice,#didomi-popup," +
    ".qc-cmp2-container,#usercentrics-root,#cmpbox,.cky-consent-container,#cookiescript_injected,.cc-window,#sp_message_container";
  const PARLA_DI_COOKIE = /\bcookies?\b|tecnologie simili|tracciament|consenso ai|consent to|similar technologies/i;
  const RE_ACCETTA = /^(ok|va bene|ho capito|accett\w*|acconsent\w*|consent\w*|accept\w*|agree|i agree|allow|got it|si,? accetto)\b/i;
  const RE_RIFIUTA = /rifiut|senza accettare|solo (?:i )?(?:cookie )?(?:necessari|tecnici|essenziali)|\bnego\b|non accett|declin|reject|refuse|deny|only necessary|necessary only|without accepting|essential only/i;
  const RE_CHIUDI = /^[×✕✖xX]$|^(?:chiudi|close)\b/i;
  const etichetta = (e) => normale(e.innerText || e.value || e.getAttribute("aria-label") || e.title);

  function trovaBanner() {
    const noto = cerca(BANNER_NOTI).find((e) => visibile(e) || (e.shadowRoot && [...e.shadowRoot.querySelectorAll("*")].some(visibile)));
    const candidati = noto ? [noto] : cerca("div,section,aside,dialog,form,[role=dialog],[role=alertdialog]").filter((e) => {
      const testo = e.innerText || "";
      if (testo.length < 30 || testo.length > 6000 || !PARLA_DI_COOKIE.test(testo) || !visibile(e)) return false;
      const s = getComputedStyle(e);
      return ["fixed", "sticky"].includes(s.position) || e.matches("dialog,[role=dialog],[role=alertdialog]") ||
        /cookie|consent|gdpr/i.test(`${e.id} ${typeof e.className === "string" ? e.className : ""}`);
    });
    for (const e of candidati) {
      const radice = e.shadowRoot || e;
      const comandi = cerca("button,a,input[type=button],input[type=submit],[role=button]", radice).filter(visibile);
      const nomi = comandi.map((c) => [etichetta(c), c.getAttribute("aria-label") || "", c.title || ""]);
      const uno = (re) => nomi.some((n) => n.some((t) => re.test(normale(t))));
      const accetta = nomi.some((n) => RE_ACCETTA.test(n[0]) && !RE_RIFIUTA.test(n[0]));
      if (!accetta && !noto) continue;
      const preselezionate = cerca("input[type=checkbox]", radice).filter((c) => c.checked && !c.disabled &&
        !/necessar|tecnic|essenzial|essential|funzional|strictly/i.test(testoCasella(c)));
      return { accetta, rifiuta: uno(RE_RIFIUTA), chiudi: uno(RE_CHIUDI), preselezionate: preselezionate.length };
    }
    return null;
  }

  function testoCasella(c) {
    const perId = c.id && c.getRootNode().querySelector(`label[for="${CSS.escape(c.id)}"]`);
    const intorno = c.closest("label") || perId || c.parentElement;
    return normale(`${intorno ? intorno.innerText : ""} ${c.getAttribute("aria-label") || ""} ${c.name} ${c.id}`);
  }

  // ---------- Tracker ----------
  const appartiene = (url, dominio) => {
    const [host, ...percorso] = dominio.split("/");
    return (url.hostname === host || url.hostname.endsWith(`.${host}`)) &&
      (!percorso.length || url.pathname.startsWith(`/${percorso.join("/")}`));
  };

  function trovaTracker() {
    const indirizzi = [];
    for (const r of performance.getEntriesByType("resource")) {
      try { indirizzi.push(new URL(r.name)); } catch { /* indirizzo non valido */ }
    }
    // Solo i nomi: il valore dei cookie non viene conservato.
    const cookie = document.cookie.split(";").map((c) => c.split("=")[0].trim()).filter(Boolean);
    const attivi = [], limitati = [];
    for (const t of TRACKER) {
      const richieste = indirizzi.filter((u) => u.hostname !== location.hostname && t.domini.some((d) => appartiene(u, d)));
      const suoi = cookie.filter((c) => t.cookie.test(c));
      if (!richieste.length && !suoi.length) continue;
      // "gcs=G100" indica che Google ha ricevuto un consenso negato: dati inviati, ma senza cookie.
      const senzaConsenso = richieste.length && richieste.every((u) => u.searchParams.get("gcs") === "G100");
      (senzaConsenso && !suoi.length ? limitati : attivi).push({ nome: t.nome, cookie: suoi });
    }
    const contenitori = CONTENITORI.filter((t) => indirizzi.some((u) => t.domini.some((d) => appartiene(u, d)))).map((t) => t.nome);
    return { attivi, limitati, contenitori };
  }

  // ---------- Informativa e moduli ----------
  const RE_LINK_PRIVACY = /privacy|protezione dei dati|trattamento dei dati|data protection|datenschutz|confidentialité/i;

  function linkInformativa(radice = document) {
    const link = cerca("a[href]", radice).filter((a) => RE_LINK_PRIVACY.test(`${etichetta(a)} ${a.getAttribute("href")}`) &&
      /^https?:/.test(a.href));
    return (link.find((a) => !/cookie/i.test(etichetta(a))) || link[0] || {}).href || "";
  }

  const DATI = [
    ["e-mail", /e-?mail/i], ["telefono", /telefon|\btel\b|phone|cellulare|mobile/i],
    ["nome", /\b(?:nome|cognome|first.?name|last.?name|full.?name|surname)\b/i],
    ["indirizzo", /\b(?:indirizzo|address|via|cap|zip)\b/i], ["data di nascita", /nascita|birth|\bbday\b/i],
    ["codice fiscale", /codice.?fiscale/i], ["dati sanitari", /patologi|allergi|malatti|\bsalute\b|sintom|disabilit/i],
  ];
  const RE_MARKETING = /newsletter|marketing|promozion|offerte|pubblicit|commercial|novità|profilazione|terze parti|terzi|partner|promotion|offers/i;

  function esaminaModuli() {
    return cerca("form").filter(visibile).map((f) => {
      const campi = [...f.querySelectorAll("input,textarea,select")].filter((c) =>
        !["hidden", "submit", "button", "checkbox", "radio", "search", "image", "reset"].includes(c.type));
      const descrizioni = campi.map((c) => `${c.type} ${c.name} ${c.id} ${c.autocomplete} ${c.placeholder || ""} ${c.getAttribute("aria-label") || ""} ${c.labels ? [...c.labels].map((l) => l.innerText).join(" ") : ""}`.replace(/[_-]/g, " "));
      const dati = DATI.filter(([, re]) => descrizioni.some((d) => re.test(d))).map(([n]) => n);
      if (campi.some((c) => c.type === "password")) dati.push("password");
      let destinazione;
      try { destinazione = new URL(f.getAttribute("action") || location.href, location.href); } catch { destinazione = location; }
      return {
        dati,
        accesso: campi.some((c) => c.type === "password") && campi.length <= 3,
        nonCifrato: location.protocol === "http:" || destinazione.protocol === "http:",
        preselezionate: [...f.querySelectorAll("input[type=checkbox]")].filter((c) => c.defaultChecked && RE_MARKETING.test(testoCasella(c))).length,
        informativa: Boolean(linkInformativa(f)) || /privacy|trattamento dei dati/i.test(f.innerText),
      };
    }).filter((m) => m.dati.length);
  }

  // ---------- Testo dell'informativa (stesse regole del semaforo in Python) ----------
  const trova = (modello, testo) => new RegExp(modello, "is").test(testo);
  const frasi = (righe) => righe.flatMap((r) => r.split(/(?<=[a-zà-ù0-9)]{2}[.;])\s+(?=[A-ZÀ-Ù])/)).map((f) => f.trim()).filter(Boolean);

  function esaminaInformativa(righe) {
    const { voci, diritti } = REGOLE_INFORMATIVA;
    const elenco = frasi(righe), testo = elenco.join("\n");
    const mancanti = (t) => Object.entries(diritti).filter(([, re]) => !trova(re, t)).map(([n]) => n);
    return voci.map((v) => {
      const esito = (colore, motivo) => ({ id: v.id, nome: v.nome, rif: v.art13, colore, motivo });
      const assente = () => v.obbligo === "sempre" ? esito("rosso", "non trovata")
        : v.obbligo !== "se applicabile" && trova(v.obbligo, testo) ? esito("rosso", "non trovata, ma il testo indica che serve")
          : esito("grigio", "non trovata: serve solo in certi casi");
      if (v.id === "diritti") {
        const m = mancanti(testo);
        return m.length === Object.keys(diritti).length ? assente()
          : m.length ? esito("giallo", `non risultano: ${m.join(", ")}`) : esito("verde", "indicati tutti e sei");
      }
      const trovate = elenco.filter((f) => trova(v.segnali, f));
      if (!trovate.length) return assente();
      if (v.completa && !(v.id === "titolare" ? [testo] : trovate).some((f) => trova(v.completa, f))) return esito("giallo", v.manca);
      return esito("verde", "trovata");
    });
  }

  function paginaInformativa() {
    const titolo = `${document.title} ${(document.querySelector("h1") || {}).innerText || ""} ${location.pathname}`;
    if (!/privacy|informativa|trattamento dei dati/i.test(titolo) || /cookie/i.test(location.pathname)) return null;
    const testo = (document.querySelector("main,article") || document.body).innerText;
    const italiano = (testo.match(/\b(?:il|dei|della|sono|per|dati|trattamento)\b/gi) || []).length;
    if (testo.length < 500) return null;
    if ((italiano * 1000) / testo.length < 5) return { lingua: false };
    return { lingua: true, voci: esaminaInformativa(testo.split("\n").map((r) => r.trim()).filter(Boolean)) };
  }

  // ---------- Dal rilievo alla segnalazione ----------
  const elenca = (n) => [...new Set(n)].join(", ");

  function valuta(d) {
    const segnalazioni = [], positivi = [];
    const nuova = (livello, titolo, spiegazione, norma) => segnalazioni.push({ livello, titolo, spiegazione, norma });
    const COOKIE = "Codice privacy, art. 122; GDPR, artt. 4 e 7; linee guida cookie del Garante (2021)";
    const t = d.primaDellaScelta || d.tracker;
    const nomi = elenca(t.attivi.map((x) => x.nome));

    if (d.primaDellaScelta) {
      if (t.attivi.length) {
        nuova("alto", "Tracker attivi prima della tua scelta",
          `Il banner chiede ancora il consenso, ma sono già attivi: ${nomi}. Se avevi già visitato il sito, alcuni cookie possono essere vecchi: riprova in una finestra in incognito.`, COOKIE);
      } else positivi.push("Nessun tracker noto attivo prima della tua scelta");
      if (t.limitati.length) nuova("medio", "Dati inviati a Google prima della scelta",
        "Google Analytics lavora in modalità senza cookie. Se sia ammesso senza consenso è discusso.", COOKIE);
    } else if (!d.banner && t.attivi.length) {
      nuova("medio", "Tracker attivi e nessun banner visibile",
        `Attivi: ${nomi}. Forse hai già accettato in passato: riprova in una finestra in incognito.`, COOKIE);
    }
    if (d.banner && d.banner.accetta && !d.banner.rifiuta) {
      if (d.banner.chiudi) positivi.push("Il banner si può chiudere senza accettare");
      else nuova("alto", "Il banner non mostra come rifiutare",
        "C'è il pulsante per accettare, ma nella prima schermata non trovo né un rifiuto né una X per chiudere.", COOKIE);
    } else if (d.banner && d.banner.rifiuta) positivi.push("Il banner permette di rifiutare");
    if (d.banner && d.banner.preselezionate) nuova("alto", "Consensi già selezionati nel banner",
      "Alcune caselle non necessarie sono già attive. Il consenso richiede un'azione positiva.", "GDPR, art. 4, n. 11, e considerando 32");

    const moduli = d.moduli;
    const inChiaro = moduli.filter((m) => m.nonCifrato);
    if (inChiaro.length) nuova("alto", "Dati inviati senza cifratura",
      `Un modulo chiede ${elenca(inChiaro.flatMap((m) => m.dati))} e usa una connessione non protetta (http).`, "GDPR, art. 32");
    else if (moduli.length) positivi.push("I moduli usano una connessione cifrata");
    if (moduli.some((m) => m.preselezionate)) nuova("alto", "Consenso al marketing già selezionato",
      "In un modulo la casella per comunicazioni commerciali è già spuntata.", "GDPR, art. 4, n. 11, e considerando 32");
    const raccolta = moduli.filter((m) => !m.accesso);
    if (!d.informativa && !d.paginaInformativa && (raccolta.length || t.attivi.length)) {
      nuova("medio", "Informativa privacy non trovata", "Il sito sembra raccogliere dati, ma in questa pagina non trovo un link all'informativa.", "GDPR, artt. 12 e 13");
    } else if (raccolta.some((m) => !m.informativa)) {
      nuova("basso", "Informativa non richiamata nel modulo", "Il link c'è nella pagina, ma non vicino al modulo che chiede i dati.", "GDPR, art. 13");
    } else if (d.informativa) positivi.push("L'informativa privacy è raggiungibile");

    if (d.paginaInformativa && d.paginaInformativa.lingua) {
      const dubbi = d.paginaInformativa.voci.filter((v) => v.colore === "rosso" || v.colore === "giallo");
      if (dubbi.length) nuova("medio", "Informativa forse incompleta",
        `Da controllare a mano, perché le regole automatiche sbagliano spesso: ${dubbi.map((v) => `${v.nome.toLowerCase()} (${v.motivo})`).join("; ")}.`, "GDPR, art. 13");
      else positivi.push("Nell'informativa trovo tutte le voci principali");
    }
    if (d.breach && d.breach.length) {
      const b = d.breach[0];
      nuova("basso", "Il sito ha avuto un data breach noto",
        `Il più recente risale al ${b.data.split("-").reverse().join("/")}${d.breach.length > 1 ? ` (in tutto ${d.breach.length})` : ""}. È un fatto passato: non dice se il sito oggi sia sicuro. Se avevi un account, cambia la password. Fonte: Have I Been Pwned.`, "GDPR, artt. 33 e 34");
    }
    const ordine = ["alto", "medio", "basso"];
    segnalazioni.sort((a, b) => ordine.indexOf(a.livello) - ordine.indexOf(b.livello));
    return { segnalazioni, positivi };
  }

  globalThis.SemaforoPrivacy = { trovaBanner, trovaTracker, linkInformativa, esaminaModuli, esaminaInformativa, paginaInformativa, valuta };
})();
