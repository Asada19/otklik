// Журнал на первом экране и выбор кнопки под систему посетителя. Без скрипта страница полностью рабочая.
const RUNS = [
  { state: "Тестировщик, удалённо из Грузии", steps: [
    ["Каналы", "sent", "Читаю открытые каналы про тестирование", "31 канал"],
    ["Отбор", "", "Подходят по словам, повторы склеены", "41 вакансия"],
    ["Оценка", "key", "Acme, Senior QA Engineer: 8 из 10", "Playwright есть"],
    ["Оценка", "key", "Globex, инженер по тестированию: 7 из 10", "гибрид, Тбилиси"],
    ["Оценка", "bad", "Initech, QA Automation: 3 из 10", "нужна Java"],
    ["Страна", "good", "Acme берёт на работу из Грузии", "удалённо"],
    ["CV", "tech", "Ставлю вперёд Playwright и проверку API", "1 страница"],
    ["Текст", "sent", "Пишу рекрутеру Acme", "черновик"],
    ["Ждёт", "good", "Прочитай, поправь и отправь", ""]] },
  { state: "Frontend-разработчик, Казахстан", steps: [
    ["Каналы", "sent", "Читаю открытые каналы про фронтенд", "32 канала"],
    ["Отбор", "", "Подходят по словам, повторы склеены", "57 вакансий"],
    ["Оценка", "key", "Umbrella, Frontend Developer: 9 из 10", "React, TypeScript"],
    ["Оценка", "bad", "Hooli, Fullstack: 4 из 10", "половина задач на PHP"],
    ["Оценка", "key", "Acme, Senior Frontend: 7 из 10", "просят Next.js"],
    ["Страна", "good", "Umbrella берёт на работу из Казахстана", "от 1 200 000 ₸"],
    ["CV", "tech", "Ставлю вперёд дизайн-систему и скорость загрузки", "1 страница"],
    ["Текст", "sent", "Пишу рекрутеру Umbrella", "черновик"],
    ["Ждёт", "good", "Прочитай, поправь и отправь", ""]] },
  { state: "Product manager, с переездом", steps: [
    ["Каналы", "sent", "Читаю открытые каналы про продукт", "27 каналов"],
    ["Отбор", "", "Подходят по словам, повторы склеены", "22 вакансии"],
    ["Оценка", "key", "Globex, Product Manager: 8 из 10", "B2B, рост"],
    ["Оценка", "bad", "Initech, Project Manager: 2 из 10", "это не продукт"],
    ["Оценка", "key", "Hooli, Senior PM: 6 из 10", "просят опыт в финтехе"],
    ["Страна", "good", "Globex помогает с переездом", "Кипр"],
    ["CV", "tech", "Ставлю вперёд запуск тарифов и онбординг", "1 страница"],
    ["Текст", "sent", "Пишу рекрутеру Globex", "черновик"],
    ["Ждёт", "good", "Прочитай, поправь и отправь", ""]] },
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
    if (i === 0) { list.replaceChildren(); title.textContent = state; word.textContent = "Идёт"; word.className = "t-key"; }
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
