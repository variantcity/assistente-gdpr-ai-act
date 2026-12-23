// Attivo solo se hai acceso il controllo automatico: esamina la pagina e aggiorna il numero sull'icona.
(() => {
  if (globalThis.semaforoAutomatico) return;
  globalThis.semaforoAutomatico = true;
  const controlla = async () => {
    try {
      const { segnalazioni } = await globalThis.semaforoEsamina();
      const conta = (l) => segnalazioni.filter((s) => s.livello === l).length;
      chrome.runtime.sendMessage({ tipo: "esito", alti: conta("alto"), medi: conta("medio") });
    } catch { /* estensione aggiornata o pagina chiusa */ }
  };
  // Due passaggi: molti banner e tracker arrivano qualche secondo dopo la pagina.
  setTimeout(controlla, 1200);
  setTimeout(controlla, 4500);
})();
