// Сцена на первом экране, кнопка под систему посетителя и предложение сменить язык. Один файл на все языки:
// слова живут в разметке. Без скрипта страница полностью рабочая, а сцена показывает последний кадр.

// ---------- сцена ----------
// Сколько стоит каждый кадр, мс. Кто в каком кадре виден, записано у элементов в data-on: «3-8» или «0-10,15-».
const BEATS = [1500, 700, 900, 1100, 1900, 1100, 1300, 1700, 500, 1500, 2600, 1500, 1500, 1500, 3000, 0];
const LAST = BEATS.length - 1;
const desk = document.getElementById("desk"), again = document.getElementById("again");
const still = matchMedia("(prefers-reduced-motion: reduce)");

if (desk && again && !still.matches) {
  const win = desk.querySelector(".win"), tray = desk.querySelector(".tray");
  const actors = [...desk.querySelectorAll("[data-on]")].map(el => [el, el.dataset.on.split(",").map(r => {
    const [from, to] = r.split("-");
    return [Number(from), to === "" ? Infinity : Number(to ?? from)];
  })]);
  let at = LAST, timer = 0, seen = false, started = false, fresh = true;
  const show = (n) => {
    at = n;
    desk.dataset.at = n;
    for (const [el, ranges] of actors) {
      el.classList.toggle("on", ranges.some(([a, b]) => n >= a && n <= b));
      el.classList.toggle("past", n > ranges.at(-1)[1]);
    }
    again.className = `textual ${n === LAST ? "done" : "run"}`;
  };
  // Окно уходит ровно в свой значок: где он, зависит от ширины экрана
  const aim = () => {
    const box = desk.getBoundingClientRect(), t = tray.getBoundingClientRect();
    win.style.transformOrigin = `${t.left - box.left - win.offsetLeft + 8}px ${t.top - box.top - win.offsetTop + 8}px`;
  };
  const step = () => {
    clearTimeout(timer);
    timer = 0;
    if (at === LAST || !seen || document.hidden) return;
    timer = setTimeout(() => { show(at + 1); step(); }, BEATS[at]);
  };
  const play = () => { started = true; again.hidden = false; aim(); show(0); step(); };
  addEventListener("resize", aim);
  document.addEventListener("visibilitychange", step);
  again.addEventListener("click", () => { if (at === LAST) { seen = true; play(); } else { show(LAST); step(); } });
  // Пока сцена почти за краем экрана, в ней последний кадр: иначе из-под края выглядывало бы пустое окно.
  // Видна сразу при открытии — к первому кадру без перехода: последний мелькнул бы.
  new IntersectionObserver(([e]) => {
    seen = e.intersectionRatio >= .4;
    if (seen && !started) {
      desk.classList.toggle("cut", fresh);
      play();
      requestAnimationFrame(() => requestAnimationFrame(() => desk.classList.remove("cut")));
    } else step();
    fresh = false;
  }, { threshold: .4 }).observe(desk);
  still.addEventListener("change", () => { if (still.matches) { show(LAST); step(); again.hidden = true; } });
}

// ---------- скачивание ----------
// Кнопка под систему посетителя — первой, остальные становятся ссылками рядом. На телефоне ставить нечего: вместо них
// одна кнопка «Открыть на компьютере», она зовёт системное меню «Поделиться».
const agent = navigator.userAgent;
const phone = /Android|iPhone|iPad|iPod/.test(agent) || (/Mac/.test(agent) && navigator.maxTouchPoints > 1);
const os = phone ? "" : /Windows/.test(agent) ? "windows" : /Linux/.test(agent) ? "linux" : /Mac/.test(agent) ? "mac" : "";
if (os) {
  document.documentElement.classList.add("os");
  for (const box of document.querySelectorAll("[data-get]")) {
    box.prepend(box.querySelector(`[data-os=${os}]`));
    for (const other of box.querySelectorAll(`[data-os]:not([data-os=${os}])`)) other.classList.add("line");
  }
}
if (phone) {
  document.documentElement.classList.add("on-phone");
  for (const row of document.querySelectorAll(".phone")) {
    row.hidden = false;
    row.parentElement.querySelector("[data-get]").before(row);
    const send = row.querySelector("[data-share]"), copy = row.querySelector("[data-copy]"), text = row.querySelector("[data-here]");
    const url = location.href.split("#")[0];
    if (navigator.share) {
      copy.remove(); text.remove();
      send.addEventListener("click", () => navigator.share({ title: document.title, url }).catch(() => { /* передумал */ }));
    } else {  // встроенный просмотр в приложениях: делиться не умеет, а копировать иногда не даёт, поэтому адрес виден и текстом
      send.remove();
      text.textContent = url.replace(/^https?:\/\//, "");
      copy.addEventListener("click", async () => {
        try { await navigator.clipboard.writeText(url); copy.classList.add("done"); } catch { getSelection().selectAllChildren(text); }
      });
    }
  }
}

// ---------- команды ----------
// У каждой команды своя кнопка «Скопировать»: её слова лежат на странице в <template>. Видна ли строка до конца, следим сами.
const sample = document.getElementById("copy");
if (sample) for (const pre of document.querySelectorAll(".text pre")) {
  const box = document.createElement("div"), button = sample.content.firstElementChild.cloneNode(true);
  const edge = () => box.classList.toggle("more", pre.scrollWidth - pre.clientWidth - pre.scrollLeft > 1);
  let timer = 0;
  box.className = "code";
  pre.before(box);
  box.append(pre, button);
  pre.addEventListener("scroll", edge, { passive: true });
  new ResizeObserver(edge).observe(pre);
  document.fonts.ready.then(edge);
  button.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(pre.textContent); } catch { getSelection().selectAllChildren(pre); return; }  // не дали: выделяем, остаётся нажать «Копировать»
    clearTimeout(timer);
    button.classList.add("done");
    timer = setTimeout(() => button.classList.remove("done"), 2000);
  });
}

// ---------- язык ----------
// Страница на другом языке, чем браузер: предлагаем его язык один раз, сами никуда не уводим.
// До 1.1 выбор хранился под именем lang-offer. По адресам тех страниц теперь другие языки, поэтому тот выбор не считается.
const OFFER = {
  ru: ["Эта страница есть на русском", "Открыть", "Закрыть"],
  en: ["This page is available in English", "Open", "Close"],
  uk: ["Ця сторінка є українською", "Відкрити", "Закрити"],
  es: ["Esta página está en español", "Abrir", "Cerrar"],
  de: ["Diese Seite gibt es auf Deutsch", "Öffnen", "Schließen"],
};
const store = { get() { try { return localStorage.getItem("lang-chosen"); } catch { return "no"; } }, set() { try { localStorage.setItem("lang-chosen", "no"); } catch { /* без памяти */ } } };
const here = document.documentElement.lang;
const want = navigator.languages.map(x => x.slice(0, 2).toLowerCase()).find(x => OFFER[x]) || "en";
const target = document.querySelector(`.langs a[hreflang=${want}]`);
document.querySelector(".langs")?.addEventListener("click", e => { if (e.target.closest("a")) store.set(); });
addEventListener("click", e => { for (const box of document.querySelectorAll(".langs[open]")) if (!box.contains(e.target)) box.open = false; });
addEventListener("keydown", e => { if (e.key === "Escape") for (const box of document.querySelectorAll(".langs[open]")) { box.open = false; box.firstElementChild.focus(); } });
if (target && want !== here && !store.get()) {
  const bar = document.createElement("aside"), link = document.createElement("a"), shut = document.createElement("button");
  const [text, open, close] = OFFER[want];
  bar.className = location.hash ? "offer low" : "offer"; bar.lang = want;  // открыли на разделе: верх страницы не виден, полоса встаёт внизу экрана
  link.href = target.getAttribute("href"); link.textContent = open; link.className = "btn small";
  shut.type = "button"; shut.ariaLabel = close; shut.textContent = "×";
  shut.addEventListener("click", () => { store.set(); bar.remove(); });
  link.addEventListener("click", () => store.set());
  bar.append(text, link, shut);
  document.body.prepend(bar);
}
// Разделы на всех языках называются одинаково: смена языка оставляет на том же месте.
const keep = () => { for (const a of document.querySelectorAll(".langs a, .offer a")) a.hash = location.hash; };
addEventListener("hashchange", keep);
keep();
