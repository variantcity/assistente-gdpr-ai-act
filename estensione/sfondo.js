const FILE = ["regole.js", "tracker.js", "analisi.js", "contenuto.js", "automatico.js"];
const SITI = { origins: ["http://*/*", "https://*/*"] };

// Allinea il controllo automatico al permesso: se lo togli dalle impostazioni di Chrome, si spegne.
async function allinea() {
  const permesso = await chrome.permissions.contains(SITI);
  const { automatico } = await chrome.storage.local.get("automatico");
  const attivi = await chrome.scripting.getRegisteredContentScripts({ ids: ["automatico"] });
  if (permesso && automatico && !attivi.length) {
    await chrome.scripting.registerContentScripts([{ id: "automatico", matches: SITI.origins, js: FILE, runAt: "document_idle" }]);
  } else if ((!permesso || !automatico) && attivi.length) {
    await chrome.scripting.unregisterContentScripts({ ids: ["automatico"] });
  }
}

chrome.runtime.onInstalled.addListener(allinea);
chrome.runtime.onStartup.addListener(allinea);
chrome.permissions.onAdded.addListener(allinea);
chrome.permissions.onRemoved.addListener(async () => { await chrome.storage.local.set({ automatico: false }); await allinea(); });
chrome.storage.onChanged.addListener((c) => { if (c.automatico) allinea(); });

chrome.runtime.onMessage.addListener((m, mittente) => {
  if (m.tipo !== "esito" || !mittente.tab) return;
  const tabId = mittente.tab.id, totale = m.alti + m.medi;
  chrome.action.setBadgeText({ tabId, text: totale ? String(totale) : "" }).catch(() => {});
  chrome.action.setBadgeBackgroundColor({ tabId, color: m.alti ? "#a8261c" : "#805600" }).catch(() => {});
  chrome.action.setTitle({ tabId, title: totale ? `${totale} possibili problemi: clicca per i dettagli` : "Nessun problema evidente" }).catch(() => {});
});
