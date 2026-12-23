// Servizi di tracciamento più diffusi. Elenco breve e scritto a mano: l'assenza da qui non prova nulla.
globalThis.TRACKER = [
  { nome: "Google Analytics", domini: ["google-analytics.com", "analytics.google.com"], cookie: /^_ga(_|$)|^_gid$|^_gat/ },
  { nome: "Google Ads", domini: ["doubleclick.net", "googleadservices.com", "googlesyndication.com"], cookie: /^_gcl_/ },
  { nome: "Meta (Facebook)", domini: ["connect.facebook.net", "facebook.com/tr"], cookie: /^_fb[pc]$/ },
  { nome: "TikTok", domini: ["analytics.tiktok.com"], cookie: /^_ttp$|^_tt_/ },
  { nome: "LinkedIn", domini: ["px.ads.linkedin.com", "snap.licdn.com"], cookie: /^li_fat_id$/ },
  { nome: "Hotjar", domini: ["hotjar.com", "hotjar.io"], cookie: /^_hj/ },
  { nome: "Microsoft Clarity", domini: ["clarity.ms"], cookie: /^_clck$|^_clsk$/ },
  { nome: "Microsoft Ads", domini: ["bat.bing.com"], cookie: /^_uet/ },
  { nome: "Pinterest", domini: ["ct.pinterest.com"], cookie: /^_pin_unauth$/ },
  { nome: "Snapchat", domini: ["tr.snapchat.com", "sc-static.net/scevent"], cookie: /^_scid$/ },
  { nome: "X (Twitter)", domini: ["ads-twitter.com", "analytics.twitter.com"], cookie: /^_twclid$/ },
  { nome: "Criteo", domini: ["criteo.com", "criteo.net"], cookie: /^cto_/ },
  { nome: "Taboola", domini: ["taboola.com"], cookie: /^taboola/ },
  { nome: "Outbrain", domini: ["outbrain.com"], cookie: /^$/ },
  { nome: "Yandex Metrica", domini: ["mc.yandex.ru", "mc.yandex.com"], cookie: /^_ym_/ },
];

// Contenitore che può caricare tracker, ma da solo non dimostra che lo faccia.
globalThis.CONTENITORI = [{ nome: "Google Tag Manager", domini: ["googletagmanager.com"] }];
