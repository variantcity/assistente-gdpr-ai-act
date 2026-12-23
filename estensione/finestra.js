const $ = (id) => document.getElementById(id);
const FILE = ["regole.js", "tracker.js", "analisi.js", "contenuto.js"];
const SITI = { origins: ["http://*/*", "https://*/*"] };
const LIVELLI = { alto: "Problema probabile", medio: "Da controllare", basso: "Informazione" };

// Il testo della pagina passa sempre da textContent: un sito non può inserire codice qui.
function el(tag, attributi = {}, ...figli) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attributi)) k === "class" ? (e.className = v) : e.setAttribute(k, v);
  e.append(...figli);
  return e;
}

async function schedaCorrente() {
  // Nei test la scheda da esaminare viene indicata nell'indirizzo.
  const indicata = Number(new URLSearchParams(location.search).get("scheda"));
  if (indicata) return chrome.tabs.get(indicata);
  return (await chrome.tabs.query({ active: true, currentWindow: true }))[0];
}

async function controlla() {
  const scheda = await schedaCorrente();
  let r;
  try {
    await chrome.scripting.executeScript({ target: { tabId: scheda.id }, files: FILE });
    [{ result: r }] = await chrome.scripting.executeScript({ target: { tabId: scheda.id }, func: () => globalThis.semaforoEsamina() });
  } catch { /* gestito sotto */ }
  if (!r) {
    $("sintesi").textContent = "Questa pagina non si può controllare. Le pagine di Chrome e il suo negozio sono protette; per le altre, ricarica e riprova.";
    return;
  }
  $("sito").textContent = r.sito;
  const n = (l) => r.segnalazioni.filter((s) => s.livello === l).length;
  $("sintesi").textContent = n("alto") || n("medio")
    ? `${n("alto")} ${n("alto") === 1 ? "problema probabile" : "problemi probabili"}, ${n("medio")} da controllare`
    : "Nessun problema evidente in questa pagina";
  const blocchi = r.segnalazioni.map((s) => el("article", {}, el("div", { class: `livello ${s.livello}` }, LIVELLI[s.livello]),
    el("h2", {}, s.titolo), el("p", {}, s.spiegazione), el("p", { class: "norma" }, s.norma)));
  if (r.positivi.length) blocchi.push(el("ul", {}, ...r.positivi.map((p) => el("li", {}, p))));
  if (/^https?:/.test(r.informativa)) blocchi.push(el("a", { class: "vai", href: r.informativa, target: "_blank", rel: "noreferrer" }, "Apri l'informativa per controllarla"));
  $("esito").replaceChildren(...blocchi);
}

async function mostraBreach() {
  const { breach } = await chrome.storage.local.get("breach");
  $("stato-breach").textContent = breach
    ? `Elenco dei data breach aggiornato al ${new Date(breach.aggiornato).toLocaleDateString("it-IT")}.`
    : "Vuoi sapere anche se il sito ha già subito un furto di dati?";
  $("aggiorna").textContent = breach ? "Aggiorna l'elenco" : "Scarica l'elenco dei data breach noti";
}

$("aggiorna").onclick = async () => {
  $("aggiorna").disabled = true;
  try {
    // Si scarica tutto l'elenco e il confronto avviene qui: nessuno viene a sapere quale sito visiti.
    const r = await fetch("https://haveibeenpwned.com/api/v3/breaches", { credentials: "omit", referrerPolicy: "no-referrer" });
    if (!r.ok) throw new Error();
    const siti = {};
    for (const b of await r.json()) {
      if (!b.Domain || !b.IsVerified || b.IsFabricated || b.IsSpamList || b.IsRetired) continue;
      (siti[b.Domain.toLowerCase()] ||= []).push({ data: b.BreachDate });
    }
    await chrome.storage.local.set({ breach: { aggiornato: Date.now(), siti } });
    await mostraBreach();
    await controlla();
  } catch {
    $("stato-breach").textContent = "Download non riuscito: riprova più tardi.";
  }
  $("aggiorna").disabled = false;
};

$("automatico").onchange = async (e) => {
  const acceso = e.target.checked;
  // La scelta si salva prima: la richiesta di permesso può chiudere questa finestra.
  chrome.storage.local.set({ automatico: acceso });
  if (acceso && !(await chrome.permissions.request(SITI))) {
    e.target.checked = false;
    await chrome.storage.local.set({ automatico: false });
  } else if (!acceso) {
    await chrome.permissions.remove(SITI).catch(() => {});
  }
};

Promise.all([chrome.storage.local.get("automatico"), chrome.permissions.contains(SITI)])
  .then(([{ automatico }, permesso]) => { $("automatico").checked = Boolean(automatico && permesso); });
mostraBreach();
controlla();
