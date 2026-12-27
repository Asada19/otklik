// Статистика сайта: какие страницы открывают, что нажимают и до чего долистывают. Без cookie и без записи на устройство.
// Человеку об этом рассказывает страница privacy/: меняешь список событий здесь, поправь и её.
import { POSTHOG, SITE } from "./config.js";

// Всё, что может уйти. Лишнее, что добавит библиотека, отбрасывает clean().
const EVENTS = {
  $pageview: [],
  download: ["os", "file", "place"],
  open_on_computer: ["place"],
  copy_link: ["place"],
  guide: ["place"],
  question: ["id"],
  language: ["to", "via"],
  section: ["id"],
};
const ALWAYS = ["page", "lang", "utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "$pathname", "$referring_domain",
  "$browser", "$browser_version", "$os", "$device_type", "$browser_language", "$timezone"];
// Без этого PostHog событие не примет или не посчитает посетителей. Адрес сети и строку браузера он сводит в номер на один день.
const WIRE = ["token", "distinct_id", "$cookieless_mode", "$process_person_profile", "$raw_user_agent", "$host", "$lib", "$lib_version", "$insert_id", "$time"];
const FILES = { dmg: "mac", exe: "windows", deb: "linux", AppImage: "linux" };

const page = document.body.dataset.page, lang = document.documentElement.lang;
const OFF = "no-stats";
let refused = false;
const off = () => refused || localStorage.getItem(OFF) !== null;
const forgets = () => { try { off(); return false; } catch { return true; } };
// браузер просит не следить или не даёт сайту запомнить отказ: тогда не считаем вовсе
const quiet = navigator.globalPrivacyControl || navigator.doNotTrack === "1" || forgets();
const allowed = () => Boolean(POSTHOG.key) && location.href.startsWith(SITE) && !quiet && !off();

// ---------- отправка: только эта часть знает о PostHog ----------
function clean(event) {
  if (!event || !allowed() || !EVENTS[event.event]) return null;
  const keep = new Set([...WIRE, ...ALWAYS, ...EVENTS[event.event]]);
  const properties = Object.fromEntries(Object.entries(event.properties).filter(([k, v]) => keep.has(k) && v != null));
  // адрес страницы и сайт, откуда пришли, без хвостов: в них бывает личное
  properties.$current_url = location.origin + location.pathname;
  return { uuid: event.uuid, event: event.event, timestamp: event.timestamp, properties };
}
async function connect() {
  const { default: posthog } = await import("./vendor/posthog-1.467.13.js");
  posthog.init(POSTHOG.key, {
    api_host: POSTHOG.host, cookieless_mode: "always", persistence: "memory", person_profiles: "never", before_send: clean,
    autocapture: false, capture_pageview: false, capture_pageleave: false, capture_performance: false, capture_heatmaps: false,
    capture_dead_clicks: false, capture_exceptions: false, rageclick: false, disable_session_recording: true, disable_surveys: true,
    disable_product_tours: true, disable_conversations: true, disable_web_experiments: true, disable_external_dependency_loading: true,
    advanced_disable_flags: true, advanced_disable_toolbar_metrics: true,
  });
  // Отказ забирает и то, что библиотека накопила или собралась повторить: без этой отметки она не отправит ничего
  Object.defineProperty(posthog, "__loaded", { get: allowed });
  return (name, props) => posthog.capture(name, props);
}

// ---------- события ----------
let send = null;
const waiting = [];
function track(name, props = {}) {
  if (!allowed()) return;
  const event = [name, { page, lang, ...props }];
  if (send) send(...event); else waiting.push(event);
}

const place = (el) => el.closest("header.top") ? "top" : el.closest("footer.foot") ? "footer" : el.closest("main > section")?.id || (page === "home" ? "hero" : page);
function clicked(e) {
  const el = e.button < 2 && e.target.closest("a, button");
  if (!el) return;
  const url = el.href ? new URL(el.href) : null;
  const file = url?.pathname.includes("/releases/latest/download/") && url.pathname.split(".").at(-1);
  if (file) track("download", { os: FILES[file], file, place: place(el) });
  else if (el.matches("[data-share]")) track("open_on_computer", { place: place(el) });
  else if (el.matches("[data-copy]")) track("copy_link", { place: place(el) });
  else if (el.matches(".langs a, .offer a")) { if (!el.ariaCurrent) track("language", { to: el.hreflang || el.parentElement.lang, via: el.closest(".offer") ? "offer" : "menu" }); }
  else if (page !== "guide" && url?.origin === location.origin && url.pathname.endsWith("/guide/")) track("guide", { place: place(el) });
}

function start() {
  track("$pageview");
  addEventListener("click", clicked, true);
  addEventListener("auxclick", clicked, true);  // средняя кнопка: в новой вкладке
  addEventListener("toggle", (e) => { if (e.target.open && e.target.dataset?.ask) track("question", { id: e.target.dataset.ask }); }, true);
  if (page === "home") {  // раздел прочитан, если простоял посреди экрана секунду, а не пролетел мимо; каждый считаем один раз
    const timers = new Map();
    const eye = new IntersectionObserver((all) => {
      for (const { isIntersecting, target } of all) {
        clearTimeout(timers.get(target));
        if (isIntersecting) timers.set(target, setTimeout(() => { eye.unobserve(target); track("section", { id: target.id }); }, 1000));
      }
    }, { rootMargin: "-45% 0px -45% 0px" });
    for (const section of document.querySelectorAll("main > section[id]")) eye.observe(section);
  }
  // Этот файл выполняется после разбора страницы, показать её библиотека не мешает. События до её загрузки лежат в очереди
  connect().then((ready) => { send = ready; for (const event of waiting.splice(0)) send(...event); }).catch(() => { /* закрыт блокировщиком */ });
}
if (allowed()) {
  if (document.prerendering) document.addEventListener("prerenderingchange", start, { once: true }); else start();
}

// ---------- «Не считать меня» на странице о приватности ----------
const box = document.querySelector("[data-stats]");
if (box && POSTHOG.key) {
  const draw = () => { box.dataset.stats = quiet ? "quiet" : off() ? "off" : "on"; };
  box.hidden = false;
  box.querySelector("button").addEventListener("click", () => {
    refused = !off();
    try { if (refused) localStorage.setItem(OFF, "1"); else localStorage.removeItem(OFF); } catch { /* места нет: отказ действует, пока страница открыта */ }
    draw();
  });
  draw();
}
