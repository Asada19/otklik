// Журнал на первом экране и выбор кнопки под систему посетителя. Без скрипта страница полностью рабочая.
const RUNS = [
  { state: "Тестування, віддалено з України", steps: [
    ["Канали", "sent", "Читаю відкриті канали про тестування", "6 каналів"],
    ["Відбір", "", "Підходять за словами, повтори склеєно", "14 вакансій"],
    ["Оцінка", "key", "Acme, Senior QA Engineer: 8 з 10", "Playwright є"],
    ["Оцінка", "key", "Umbrella, Mobile QA Engineer: 7 з 10", "гібрид, Львів"],
    ["Оцінка", "bad", "Initech, QA Automation: 3 з 10", "потрібна Java"],
    ["Країна", "good", "В Acme можна працювати з України", "віддалено"],
    ["CV", "tech", "Виношу наперед Playwright і перевірку API", "1 сторінка"],
    ["Текст", "sent", "Пишу рекрутеру Acme", "чернетка"],
    ["Чекає", "good", "Прочитай, виправ і надішли", ""]] },
  { state: "Frontend-розробка, Польща", steps: [
    ["Канали", "sent", "Читаю відкриті канали про фронтенд", "6 каналів"],
    ["Відбір", "", "Підходять за словами, повтори склеєно", "18 вакансій"],
    ["Оцінка", "key", "Umbrella, Frontend Developer: 9 з 10", "React, TypeScript"],
    ["Оцінка", "bad", "Hooli, Fullstack: 4 з 10", "половина завдань на PHP"],
    ["Оцінка", "key", "Acme, Senior Frontend: 7 з 10", "просять Next.js"],
    ["Країна", "good", "В Umbrella можна працювати з Польщі", "від 18 000 zł"],
    ["CV", "tech", "Виношу наперед дизайн-систему та швидкість завантаження", "1 сторінка"],
    ["Текст", "sent", "Пишу рекрутеру Umbrella", "чернетка"],
    ["Чекає", "good", "Прочитай, виправ і надішли", ""]] },
  { state: "Product manager, з переїздом", steps: [
    ["Канали", "sent", "Читаю відкриті канали про продукт", "4 канали"],
    ["Відбір", "", "Підходять за словами, повтори склеєно", "7 вакансій"],
    ["Оцінка", "key", "Globex, Product Manager: 8 з 10", "B2B, зростання"],
    ["Оцінка", "bad", "Initech, Project Manager: 2 з 10", "це не продукт"],
    ["Оцінка", "key", "Hooli, Senior PM: 6 з 10", "просять досвід у фінтеху"],
    ["Країна", "good", "Globex допомагає з переїздом", "Кіпр"],
    ["CV", "tech", "Виношу наперед запуск тарифів і онбординг", "1 сторінка"],
    ["Текст", "sent", "Пишу рекрутеру Globex", "чернетка"],
    ["Чекає", "good", "Прочитай, виправ і надішли", ""]] },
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
  const done = () => { word.textContent = "Готово"; word.className = "t-good"; };
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let n = 0, i = 0, timer = 0, seen = false;
  const show = () => { title.textContent = RUNS[n].state; list.replaceChildren(...RUNS[n].steps.map(line)); done(); };
  const tick = () => {
    timer = 0;
    if (!seen || document.hidden || still.matches) return;
    const { state, steps } = RUNS[n];
    if (i === 0) { list.replaceChildren(); title.textContent = state; word.textContent = "Триває"; word.className = "t-key"; }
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
