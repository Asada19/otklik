// Журнал на первом экране и выбор кнопки под систему посетителя. Без скрипта страница полностью рабочая.
const RUNS = [
  { state: "QA, en remoto desde España", steps: [
    ["Canales", "sent", "Leo canales públicos de QA", "6 canales"],
    ["Filtro", "", "Coinciden por palabras, sin repetidas", "14 ofertas"],
    ["Nota", "key", "Acme, Senior QA Engineer: 8 de 10", "tienes Playwright"],
    ["Nota", "key", "Umbrella, Mobile QA Engineer: 7 de 10", "híbrido, Valencia"],
    ["Nota", "bad", "Initech, QA Automation: 3 de 10", "piden Java"],
    ["País", "good", "En Acme se puede trabajar desde España", "en remoto"],
    ["CV", "tech", "Pongo delante Playwright y las pruebas de API", "1 página"],
    ["Texto", "sent", "Escribo al reclutador de Acme", "borrador"],
    ["Espera", "good", "Léelo, corrígelo y envíalo", ""]] },
  { state: "Desarrollo frontend, México", steps: [
    ["Canales", "sent", "Leo canales públicos de frontend", "6 canales"],
    ["Filtro", "", "Coinciden por palabras, sin repetidas", "18 ofertas"],
    ["Nota", "key", "Umbrella, Frontend Developer: 9 de 10", "React, TypeScript"],
    ["Nota", "bad", "Hooli, Fullstack: 4 de 10", "la mitad es PHP"],
    ["Nota", "key", "Acme, Senior Frontend: 7 de 10", "piden Next.js"],
    ["País", "good", "En Umbrella se puede trabajar desde México", "desde 60 000 MXN"],
    ["CV", "tech", "Pongo delante el sistema de diseño y la velocidad de carga", "1 página"],
    ["Texto", "sent", "Escribo al reclutador de Umbrella", "borrador"],
    ["Espera", "good", "Léelo, corrígelo y envíalo", ""]] },
  { state: "Product manager, con traslado", steps: [
    ["Canales", "sent", "Leo canales públicos de producto", "4 canales"],
    ["Filtro", "", "Coinciden por palabras, sin repetidas", "7 ofertas"],
    ["Nota", "key", "Globex, Product Manager: 8 de 10", "B2B, crecimiento"],
    ["Nota", "bad", "Initech, Project Manager: 2 de 10", "no es producto"],
    ["Nota", "key", "Hooli, Senior PM: 6 de 10", "piden experiencia en fintech"],
    ["País", "good", "Globex ayuda con el traslado", "Chipre"],
    ["CV", "tech", "Pongo delante el lanzamiento de tarifas y el onboarding", "1 página"],
    ["Texto", "sent", "Escribo al reclutador de Globex", "borrador"],
    ["Espera", "good", "Léelo, corrígelo y envíalo", ""]] },
];
const run = document.getElementById("run");
if (run) {
  const list = run.querySelector("ol"), [word, title] = run.querySelector(".state").children;
  const line = ([tag, tone, text, fact]) => {
    const li = document.createElement("li"), b = document.createElement("b"), s = document.createElement("span"), em = document.createElement("em");
    b.textContent = tag; s.textContent = text; em.textContent = fact;
    if (tone) b.className = `t-${tone}`;
    li.append(b, s, em);
    return li;
  };
  const done = () => { word.textContent = "Listo"; word.className = "t-good"; };
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let n = 0, i = 0, timer = 0, seen = false;
  const show = () => { title.textContent = RUNS[n].state; list.replaceChildren(...RUNS[n].steps.map(line)); done(); };
  const tick = () => {
    timer = 0;
    if (!seen || document.hidden || still.matches) return;
    const { state, steps } = RUNS[n];
    if (i === 0) { list.replaceChildren(); title.textContent = state; word.textContent = "En marcha"; word.className = "t-key"; }
    if (i < steps.length) {
      list.append(line(steps[i++]));
      if (i === steps.length) done();
      timer = setTimeout(tick, i === steps.length ? 5200 : 620);
    } else { i = 0; n = (n + 1) % RUNS.length; tick(); }
  };
  show();
  const wake = () => { if (!timer) tick(); };
  if (!still.matches) {
    new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen) wake(); }, { threshold: .25 }).observe(run);
    document.addEventListener("visibilitychange", wake);
  }
}

// --- дальше без перевода ---
// Кнопка под систему посетителя — первой, остальные становятся второстепенными.
const agent = navigator.userAgent;
const os = /Android|iPhone|iPad/.test(agent) ? "" : /Windows/.test(agent) ? "windows" : /Linux/.test(agent) ? "linux" : /Mac/.test(agent) ? "mac" : "";
if (os) {
  for (const box of document.querySelectorAll("[data-get]")) {
    box.prepend(box.querySelector(`[data-os=${os}]`));
    for (const other of box.querySelectorAll(`[data-os]:not([data-os=${os}])`)) other.classList.add("line");
  }
}

// Страница на другом языке, чем браузер: предлагаем его язык один раз, сами никуда не уводим.
const OFFER = {
  ru: ["Эта страница есть на русском", "Открыть", "Закрыть"],
  en: ["This page is available in English", "Open", "Close"],
  uk: ["Ця сторінка є українською", "Відкрити", "Закрити"],
  es: ["Esta página está en español", "Abrir", "Cerrar"],
  de: ["Diese Seite gibt es auf Deutsch", "Öffnen", "Schließen"],
};
const store = { get() { try { return localStorage.getItem("lang-offer"); } catch { return "no"; } }, set() { try { localStorage.setItem("lang-offer", "no"); } catch { /* без памяти */ } } };
const here = document.documentElement.lang;
const want = navigator.languages.map(x => x.slice(0, 2).toLowerCase()).find(x => OFFER[x]) || "en";
const target = document.querySelector(`.langs a[hreflang=${want}]`);
document.querySelector(".langs")?.addEventListener("click", e => { if (e.target.closest("a")) store.set(); });
addEventListener("click", e => { for (const box of document.querySelectorAll(".langs[open]")) if (!box.contains(e.target)) box.open = false; });
addEventListener("keydown", e => { if (e.key === "Escape") for (const box of document.querySelectorAll(".langs[open]")) { box.open = false; box.firstElementChild.focus(); } });
if (target && want !== here && !store.get()) {
  const bar = document.createElement("aside"), link = document.createElement("a"), shut = document.createElement("button");
  const [text, open, close] = OFFER[want];
  bar.className = "offer"; bar.lang = want;
  link.href = target.getAttribute("href"); link.textContent = open; link.className = "btn small";
  shut.type = "button"; shut.ariaLabel = close; shut.textContent = "×";
  shut.addEventListener("click", () => { store.set(); bar.remove(); });
  link.addEventListener("click", () => store.set());
  bar.append(text, link, shut);
  document.body.prepend(bar);
}
