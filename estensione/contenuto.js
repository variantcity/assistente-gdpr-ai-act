// Eseguito nella pagina. Se viene inserito due volte, la seconda riusa lo stato della prima.
(() => {
  if (globalThis.semaforoEsamina) return;
  const S = globalThis.SemaforoPrivacy;
  let primaDellaScelta = null;

  async function breachNoti() {
    const { breach } = await chrome.storage.local.get("breach");
    const host = location.hostname.replace(/^www\./, "");
    return Object.entries((breach && breach.siti) || {})
      .filter(([dominio]) => host === dominio || host.endsWith(`.${dominio}`))
      .flatMap(([, elenco]) => elenco).sort((a, b) => b.data.localeCompare(a.data));
  }

  globalThis.semaforoEsamina = async () => {
    const banner = S.trovaBanner(), tracker = S.trovaTracker();
    // Finché il banner è visibile la scelta non è stata fatta: ciò che è attivo ora è "prima".
    if (banner) primaDellaScelta = tracker;
    const informativa = S.linkInformativa();
    const esito = S.valuta({ banner, tracker, primaDellaScelta, informativa, moduli: S.esaminaModuli(),
      paginaInformativa: S.paginaInformativa(), breach: await breachNoti() });
    return { ...esito, sito: location.hostname, informativa };
  };
})();
