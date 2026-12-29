"""Статистика сайта в настоящем Chrome. Страницы и заглушку PostHog отдаёт этот же файл с 127.0.0.1, любые другие адреса
браузеру не открываются вовсе, поэтому в настоящий проект отсюда ничего не уходит.

Перехватывать запросы самим браузером нельзя: то, что страница отправляет, закрываясь, проходит мимо перехвата.

    uv run --with playwright --with pytest python -m pytest tests -q
"""
import contextlib
import gzip
import hashlib
import html
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlsplit

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SITE = re.search(r'SITE = "([^"]*)"', (ROOT / "config.js").read_text(encoding="utf-8"))[1]
LANGS = ("", "ru/", "uk/", "es/", "de/")
# что может быть в событии: общий список, у каждого события ещё свои поля
WIRE = {"token", "distinct_id", "$cookieless_mode", "$process_person_profile", "$raw_user_agent", "$host", "$lib", "$lib_version", "$insert_id", "$time"}
ALWAYS = {"page", "lang", "$current_url", "$pathname", "$referring_domain", "$browser", "$browser_version", "$os", "$device_type", "$browser_language", "$timezone"}
UTM = {"utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term"}
OWN = {"$pageview": set(), "download": {"os", "file", "place"}, "open_on_computer": {"place"}, "copy_link": {"place"}, "guide": {"place"},
       "question": {"id"}, "language": {"to", "via"}, "section": {"id"}}


class Visit:
    def __init__(self, page, site, sent, other):
        self.page, self.site, self.sent, self.other = page, site, sent, other

    def open(self, path="", **kw):
        self.page.goto(self.site + path, **kw)
        self.page.wait_for_load_state("networkidle")
        return self

    def events(self, wait=3400):  # библиотека копит события три секунды
        self.page.wait_for_timeout(wait)
        return [e for r in self.sent for e in r["events"]]

    def said(self, *names):
        return [(e["event"], {k: e["properties"][k] for k in sorted(OWN[e["event"]])}) for e in self.events() if not names or e["event"] in names]


def unpack(raw):
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    body = json.loads(parse_qs(raw.decode())["data"][0] if raw[:5] == b"data=" else raw)
    return body if isinstance(body, list) else body.get("batch", [body])


class Stub(BaseHTTPRequestHandler):
    """Сайт и PostHog на разных портах: для браузера это чужие друг другу адреса, как и в жизни."""
    protocol_version = "HTTP/1.1"

    def answer(self, body=b"", kind="application/json", status=200):
        self.send_response(status)
        for name, value in (("Content-Type", kind), ("Content-Length", str(len(body))), ("Access-Control-Allow-Origin", self.headers.get("Origin", "*")),
                            ("Access-Control-Allow-Credentials", "true"), ("Access-Control-Allow-Headers", "content-type")):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if not self.server.config:
            self.server.sent.append({"url": self.path, "headers": dict(self.headers), "events": []})
            return self.answer(b"{}")
        if path == "/favicon.ico":
            return self.answer()
        file = self.server.folder / path.removeprefix(self.server.base)
        file = file / "index.html" if file.is_dir() else file
        if not path.startswith(self.server.base) or not file.is_file():  # как GitHub Pages
            return self.answer((self.server.folder / "404.html").read_bytes(), "text/html", 404)
        self.answer(self.server.config.encode() if file.name == "config.js" else file.read_bytes(), mimetypes.guess_type(file.name)[0] or "application/octet-stream")

    def do_OPTIONS(self):
        self.answer()

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.sent.append({"url": self.path, "headers": dict(self.headers), "events": unpack(raw)})
        self.answer(b'{"status": 1}')

    def log_message(self, *_):
        pass


@pytest.fixture(scope="module")
def chrome():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", args=["--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"])
        agent = browser.new_page().evaluate("navigator.userAgent").replace("Headless", "")  # иначе библиотека сочтёт нас роботом
        yield browser, agent
        browser.close()


@contextlib.contextmanager
def listening(config="", folder=ROOT, base="/"):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    server.sent, server.config, server.address = [], config, f"http://127.0.0.1:{server.server_port}"
    server.folder, server.base = folder, base
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


@contextlib.contextmanager
def visit(chrome, key="phc_test", site="", script="", folder=ROOT, base="/otklik/", **look):
    browser, agent = chrome
    with listening() as hog, listening((ROOT / "config.js").read_text(encoding="utf-8"), folder, base) as web:
        for name, value in (("SITE = ", site or web.address + base), ("key: ", key), ("host: ", hog.address)):
            web.config = re.sub(rf'{name}"[^"]*"', f'{name}"{value}"', web.config)
        context = browser.new_context(**({"viewport": {"width": 1280, "height": 800}, "user_agent": agent} | look))
        context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => false});" + script)
        other = []
        context.route(re.compile("^https://"), lambda route: (other.append(route.request.url), route.fulfill(status=204)))  # ссылки «Скачать»
        try:
            yield Visit(context.new_page(), web.address + base, hog.sent, other)
        finally:
            context.close()


# всё, что страница пишет на устройство, даже если тут же стирает
WRITES = """window.writes = [];
const cookie = Object.getOwnPropertyDescriptor(Document.prototype, 'cookie'), put = Storage.prototype.setItem;
Object.defineProperty(Document.prototype, 'cookie', {...cookie, set(v) { writes.push('cookie ' + v); cookie.set.call(this, v); }});
Storage.prototype.setItem = function (k, v) { writes.push(k); put.call(this, k, v); };"""


def arrived(page, anchor):
    """Страница плавно едет к разделу: ждём, пока он встанет под шапкой, как бы долго она ни ехала."""
    page.wait_for_function("id => { const y = document.getElementById(id).getBoundingClientRect().y; return y > 0 && y < 200; }", arg=anchor)


def stored(page):
    return page.evaluate("async () => [document.cookie, {...localStorage}, {...sessionStorage}, (await indexedDB.databases()).map(d => d.name)]")


def test_a_visit_from_start_to_finish(chrome):
    with visit(chrome, locale="ru-RU") as v:
        v.open("ru/?utm_source=habr&utm_campaign=launch&gclid=SECRET1&email=me%40mail.ru#how", referer="https://www.google.com/search?q=SECRET2")
        p = v.page
        for block in ("models", "how", "control", "privacy", "faq", "download"):
            p.locator(f"#{block}").evaluate("e => e.scrollIntoView({block: 'center', behavior: 'instant'})")
            p.wait_for_timeout(2500)  # раздел прочитан через секунду, остальное — запас для загруженного компьютера
        p.locator(".faq summary").nth(2).click()
        p.locator(".faq summary").nth(2).click()  # закрыл: второй раз не считаем
        p.locator("#download [data-get] a").first.click()
        p.locator("#download .needs a").click()
        p.locator("#download a[href='guide/']").click()
        p.wait_for_url("**/ru/guide/")
        p.wait_for_load_state("networkidle")
        p.locator(".langs summary").click()
        p.locator(".langs a[hreflang=de]").click()
        p.wait_for_url("**/de/guide/")
        p.wait_for_load_state("networkidle")
        got = v.said()
        assert [x for x in got if x[0] != "section"] == [
            ("$pageview", {}), ("question", {"id": "price"}), ("download", {"file": "dmg", "os": "mac", "place": "download"}),
            ("download", {"file": "AppImage", "os": "linux", "place": "download"}), ("guide", {"place": "download"}),
            ("$pageview", {}), ("language", {"to": "de", "via": "menu"}), ("$pageview", {})]
        # каждый раздел один раз; порядок не проверяем: страница открылась на «how», и на загруженном компьютере он успевает стать первым
        assert sorted(x[1]["id"] for x in got if x[0] == "section") == sorted(["models", "how", "control", "privacy", "faq", "download"])
        assert [(e["properties"]["page"], e["properties"]["lang"]) for e in v.events(0) if e["event"] == "$pageview"] == [("home", "ru"), ("guide", "ru"), ("guide", "de")]
        first = v.events(0)[0]["properties"]
        assert (first["utm_source"], first["utm_campaign"], first["$referring_domain"], first["$current_url"]) == ("habr", "launch", "www.google.com", v.site + "ru/")
        for e in v.events(0):
            assert set(e) <= {"uuid", "event", "timestamp", "properties", "offset"}, e
            assert set(e["properties"]) <= WIRE | ALWAYS | UTM | OWN[e["event"]], set(e["properties"]) - WIRE - ALWAYS - UTM - OWN[e["event"]]
            assert e["properties"]["$cookieless_mode"] is True and e["properties"]["distinct_id"] == "$posthog_cookieless"
        everything = json.dumps(v.sent)
        assert not [x for x in ("SECRET", "gclid", "mail.ru", "email") if x in everything]
        assert {urlsplit(r["url"]).path for r in v.sent} == {"/e/"} and all("releases/latest/download" in x for x in v.other)
        assert stored(p) == ["", {"lang-chosen": "no"}, {}, []]  # это выбор языка из меню, статистика не пишет ничего


def test_sections_flown_past_are_not_read(chrome):
    """«Скачать» в шапке прокручивает всю страницу: прочитан только последний раздел."""
    with visit(chrome) as v:
        v.open().page.locator("header.top a[href='#download']").first.click()
        assert v.said("section") == [("section", {"id": "download"})]


@pytest.mark.parametrize("storage", ["", "Object.defineProperty(window, 'localStorage', {get: () => null});"])
def test_nothing_is_written_to_the_device(chrome, storage):
    with visit(chrome, script=WRITES + storage) as v:
        p = v.open("guide/").page
        assert [e["event"] for e in v.events()] == ([] if storage else ["$pageview"])
        assert set(p.evaluate("writes")) <= {"__mplssupport__"}  # проба самой библиотеки: записала, стёрла, и больше ничего


def test_phone(chrome):
    phone = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "locale": "en-GB",
             "user_agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"}
    with visit(chrome, script="navigator.share = async () => {};", **phone) as v:
        v.open().page.locator(".hero [data-share]").tap()
        assert v.said("open_on_computer", "copy_link") == [("open_on_computer", {"place": "hero"})]
        assert v.events(0)[0]["properties"]["$device_type"] == "Mobile" and stored(v.page) == ["", {}, {}, []]
    with visit(chrome, script="Object.defineProperty(navigator, 'share', {value: undefined});", **phone) as v:
        v.open("ru/").page.locator(".hero [data-copy]").tap()
        assert v.said("open_on_computer", "copy_link") == [("copy_link", {"place": "hero"})]
        v.page.locator(".offer a").tap()
        v.page.wait_for_url(v.site)
        assert v.said("language") == [("language", {"to": "en", "via": "offer"})]


SILENT = {
    "ключ пустой": {"key": ""},
    "другой адрес": {"site": "https://example.com/"},
    "Global Privacy Control": {"script": "Object.defineProperty(navigator, 'globalPrivacyControl', {get: () => true});"},
    "Do Not Track": {"script": "Object.defineProperty(navigator, 'doNotTrack', {get: () => '1'});"},
    "отказался": {"script": "localStorage.setItem('no-stats', '1');"},
    "отказ некуда записать": {"script": "Object.defineProperty(window, 'localStorage', {get: () => { throw new DOMException('no', 'SecurityError'); }});"},
}


@pytest.mark.parametrize("why", SILENT)
def test_nothing_leaves(chrome, why):
    with visit(chrome, **SILENT[why]) as v:
        loaded = []
        v.page.on("request", lambda r: loaded.append(r.url))
        v.open().page.locator(".faq summary").first.click()
        v.page.locator(".hero [data-get] a").first.click()
        v.page.wait_for_timeout(3400)
        assert v.sent == [] and not [x for x in loaded if "posthog" in x]  # библиотека даже не загружается


def test_opt_out_button(chrome):
    with visit(chrome, locale="ru-RU") as v:
        p = v.open("ru/privacy/").page
        box = p.locator("[data-stats]")
        assert box.inner_text().strip() == "Не считать меня на этом сайте"
        assert [e["event"] for e in v.events()] == ["$pageview"]
        box.locator("button").click()
        assert "Снова считать" in box.inner_text() and "Больше не считаем" in box.inner_text()
        v.open("ru/privacy/").open("ru/").page.locator(".faq summary").first.click()
        assert len(v.events()) == 1 and stored(p)[1] == {"no-stats": "1"}
        v.open("ru/privacy/").page.locator("[data-stats] button").click()
        assert stored(p)[1] == {}
        v.open()
        assert len(v.events()) == 2


def test_opt_out_works_even_when_it_cannot_be_saved(chrome):
    with visit(chrome, script="Storage.prototype.setItem = () => { throw new DOMException('full', 'QuotaExceededError'); };", locale="ru-RU") as v:
        p = v.open("ru/privacy/").page
        p.locator("[data-stats] button").click()
        assert "Больше не считаем" in p.locator("[data-stats]").inner_text()
        p.locator(".langs summary").click()
        p.locator(".langs a[hreflang=de]").click(modifiers=["Alt"])
        assert "language" not in [e["event"] for e in v.events()]


@pytest.mark.parametrize("then", ["остался", "закрыл страницу", "ушёл по ссылке", "был без сети", "открыта вторая вкладка"])
def test_opt_out_takes_back_what_has_not_left(chrome, then):
    """Библиотека копит события три секунды, а неотправленные повторяет. После отказа не уходит и то, что было до него."""
    with visit(chrome, locale="ru-RU") as v:
        if then == "открыта вторая вкладка":
            v.page = v.open("ru/").page.context.new_page()
        p = v.open("ru/privacy/").page
        if then == "был без сети":
            p.context.set_offline(True)
            p.wait_for_timeout(3400)
        p.locator("[data-stats] button").click()
        p.context.set_offline(False)
        if then == "закрыл страницу":
            p.close()
            v.page = p.context.new_page()
        elif then == "ушёл по ссылке":
            v.open("ru/")
        assert v.events(8000 if then == "был без сети" else 3400) == []


def test_short_visit_is_counted_once(chrome):
    """Страницу закрыли раньше, чем библиотека отправила накопленное: посещение не потерялось и не удвоилось."""
    with visit(chrome) as v:
        p = v.open("privacy/").page
        assert v.events(0) == []
        p.close()
        v.page = p.context.new_page()
        assert [e["event"] for e in v.events()] == ["$pageview"]


def test_quiet_browser_sees_why(chrome):
    with visit(chrome, script=SILENT["Do Not Track"]["script"], locale="ru-RU") as v:
        box = v.open("ru/privacy/").page.locator("[data-stats]")
        assert box.inner_text().strip() == "Браузер просит не следить, поэтому мы тебя не считаем."


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", [360, 1280])
def test_pages_fit_and_links_work(chrome, lang, width):
    """Ничего не вылезает за край, внутренние ссылки и якоря настоящие, ошибок в консоли нет."""
    with visit(chrome, viewport={"width": width, "height": 800}) as v:
        errors = []
        v.page.on("console", lambda m: m.type == "error" and errors.append(m.text))
        v.page.on("pageerror", lambda e: errors.append(str(e)))
        for path in ("", "guide/", "privacy/", "server/"):
            p = v.open(lang + path).page
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), path
            if not path:  # кнопки последнего шага в сценке названы как в приложении, а длинное название переносится
                assert p.locator(".launch .cta").evaluate_all("all => all.map(e => e.offsetWidth > 0 && e.offsetWidth <= e.parentElement.clientWidth)") == [True, True]
            for href in p.evaluate("[...document.querySelectorAll('a[href]')].map(a => a.href)"):
                if href.startswith(v.site):
                    file, _, anchor = href[len(v.site):].partition("#")
                    html = (ROOT / file / "index.html").read_text(encoding="utf-8")
                    assert not anchor or f'id="{anchor}"' in html, href
        assert errors == []


@pytest.mark.parametrize("lang", LANGS)
def test_guide_shows_the_app(chrome, lang):
    """Снимки программы на языке страницы, в светлой теме и в тёмной: последний шаг настройки, «Простой» и «Профи»."""
    for theme, name in (("light", ""), ("dark", "-dark")):
        with visit(chrome, color_scheme=theme) as v:
            all_ = v.open(lang + "guide/").page.locator(".shot img")
            assert all_.count() == 3
            for i, what in enumerate(("setup", "simple", "pro")):
                img = all_.nth(i)
                img.scroll_into_view_if_needed()
                v.page.wait_for_function("(i) => document.querySelectorAll('.shot img')[i].naturalWidth", arg=i)
                src, real, shown = img.evaluate("e => [e.currentSrc, e.naturalWidth / e.naturalHeight, e.width / e.height]")
                assert src.endswith(f"/media/{what}-{lang.strip('/') or 'en'}{name}.webp") and abs(real - shown) < .01


COPY = {"": ("Copy", "Copied"), "ru/": ("Скопировать", "Скопировано"), "uk/": ("Скопіювати", "Скопійовано"), "es/": ("Copiar", "Copiado"), "de/": ("Kopieren", "Kopiert")}
CLIPBOARD = "Object.defineProperty(navigator, 'clipboard', {value: {writeText: async (text) => { %s }}});"


@pytest.mark.parametrize("lang", LANGS)
def test_commands_are_copied_whole(chrome, lang):
    """У каждой команды кнопка на языке страницы: копирует всё, что в блоке, и в статистику об этом ничего не уходит."""
    with visit(chrome, script=CLIPBOARD % "window.copied = text;") as v:
        for path in ("guide/", "server/"):
            p = v.open(lang + path).page
            blocks = p.locator(".text pre")
            texts = blocks.all_text_contents()
            buttons = p.locator(".code button")
            assert texts and buttons.count() == len(texts) == p.locator(".code").count()
            for i, text in enumerate(texts):
                before, after = (buttons.nth(i).get_by_text(x, exact=True) for x in COPY[lang])
                assert before.is_visible() and not after.is_visible()
                buttons.nth(i).click()
                after.wait_for()
                assert not before.is_visible() and p.evaluate("copied") == text
            before.wait_for()  # надпись возвращается сама
        assert {e["event"] for e in v.events()} == {"$pageview"}


@pytest.mark.parametrize("width", [360, 1280])
def test_long_command_shows_that_it_goes_on(chrome, width):
    """Строка, которой не хватило места, у края бледнеет, пока её не долистали. Короткая команда цела."""
    with visit(chrome, viewport={"width": width, "height": 800}) as v:
        p = v.open("server/").page
        long, short = (p.locator(".code", has_text=x).first for x in ("install.sh", "daymoon setup"))
        fades = "e => getComputedStyle(e.querySelector('pre')).maskImage !== 'none'"
        assert long.evaluate(fades) and not short.evaluate(fades)
        text, button = (long.locator(x).bounding_box() for x in ("pre", "button"))  # кнопка не лежит на тексте: рядом с ним или под ним
        assert text["x"] + text["width"] <= button["x"] or text["y"] + text["height"] <= button["y"]
        block = long.bounding_box()
        assert block["y"] + block["height"] - button["y"] - button["height"] >= 10  # и не прилипла к нижнему краю
        long.locator("pre").evaluate("e => { e.scrollLeft = e.scrollWidth; }")
        p.wait_for_function("e => getComputedStyle(e.querySelector('pre')).maskImage === 'none'", arg=long.element_handle())


def test_command_is_selected_when_it_cannot_be_copied(chrome):
    with visit(chrome, script=CLIPBOARD % "throw new DOMException('no', 'NotAllowedError');") as v:
        p = v.open("server/").page
        block = p.locator(".code").first
        block.locator("button").click()
        p.wait_for_function("getSelection().toString().length > 0")
        assert p.evaluate("getSelection().toString().trim()") == block.locator("pre").text_content().strip()
        assert block.get_by_text("Copy", exact=True).is_visible()  # «скопировано» не говорим
    with visit(chrome, java_script_enabled=False) as v:  # без скрипта кнопок нет, команды на месте
        p = v.open("server/").page
        assert p.locator(".text pre").first.is_visible() and p.locator(".text pre + button, .code").count() == 0


@pytest.mark.parametrize("lang", LANGS)
def test_own_server_is_easy_to_find(chrome, lang):
    """О своём сервере говорят строка «Компьютер» на главной и подвал каждой страницы, а не только закрытый вопрос."""
    with visit(chrome) as v:
        p = v.open(lang).page
        assert p.locator("#privacy dd").last.locator("a").evaluate_all("all => all.map(a => a.href)") == [f"{v.site}{lang}server/"]
        for path in ("", "guide/", "privacy/", "server/"):
            p = v.open(lang + path).page
            assert p.locator("footer.foot nav").first.locator("a").evaluate_all("all => all.map(a => a.href)").count(f"{v.site}{lang}server/") == 1, path


@pytest.mark.parametrize("width", [360, 1280])
def test_language_bar_is_seen_from_a_deep_link(chrome, width):
    """До 1.1 русская инструкция лежала на месте английской, и ссылки на её разделы остались. Полосу видно и посреди страницы,
    а выбор, сделанный на старом сайте, её не прячет: там он говорил о других адресах."""
    with visit(chrome, script="localStorage.setItem('lang-offer', 'no');", viewport={"width": width, "height": 800}, locale="ru-RU") as v:
        p = v.open("guide/#windows").page
        arrived(p, "windows")
        bar, title = p.locator(".offer").bounding_box(), p.locator("#windows").bounding_box()
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert 0 <= title["y"] and title["y"] + title["height"] <= bar["y"] and bar["y"] + bar["height"] <= 800
        parts = [p.locator(x).bounding_box() for x in (".offer a", ".offer button")]
        assert parts[0]["x"] + parts[0]["width"] <= parts[1]["x"] and parts[1]["x"] + parts[1]["width"] <= bar["x"] + bar["width"]
        p.locator(".offer a").click()
        p.wait_for_url(v.site + "ru/guide/#windows")
        arrived(p, "windows")
        assert p.locator(".offer").count() == 0
        assert v.open("guide/").page.locator(".offer").count() == 0  # выбор сделан, больше не спрашиваем


def test_changing_the_language_keeps_the_section(chrome):
    with visit(chrome, locale="ru-RU") as v:
        p = v.open("server/#docker").page
        links = "[...document.querySelectorAll('.langs a, .offer a')].map(a => new URL(a.href).hash)"
        assert p.evaluate(links) == ["#docker"] * 6  # пять языков в меню и полоса
        p.locator(".text a[href='#backup'], nav a[href='#backup']").first.click()
        p.wait_for_function(f"{links}.every(x => x === '#backup')")
        p.go_back()
        p.wait_for_function(f"{links}.every(x => x === '#docker')")
        p.locator(".langs summary").click()
        p.locator(".langs a[hreflang=de]").click()
        p.wait_for_url(v.site + "de/server/#docker")
        arrived(p, "docker")
        assert v.open("ru/").page.evaluate(links) == [""] * 5  # без раздела адреса чистые


@pytest.mark.parametrize("archive", ["целый", "обрезан", "без суммы"])
def test_docker_update_keeps_the_old_version_if_the_download_failed(tmp_path, archive):
    """Блок обновления со страницы как есть, вставленный в bash. Вместо Docker заглушка, вместо выпуска архив с тем же устройством."""
    blocks = {html.unescape(x) for lang in LANGS for x in re.findall(r"<pre><code>([^<]*rm -rf daymoon/app[^<]*)</code></pre>", (ROOT / lang / "server/index.html").read_text(encoding="utf-8"))}
    assert len(blocks) == 1  # на всех языках одно и то же
    home, bin_, pack = tmp_path / "home", tmp_path / "bin", tmp_path / "pack/daymoon-server"
    for folder, version in ((home / "daymoon", "старая"), (pack, "новая")):
        (folder / "app").mkdir(parents=True)
        (folder / "app/version").write_text(version, encoding="utf-8")
    (home / "daymoon/app/gone.py").touch()
    (pack / "app/big").write_bytes(os.urandom(200_000))
    name = "daymoon-server-linux-x86_64.tar.gz"
    subprocess.run(["tar", "-czf", home / name, "-C", pack.parent, pack.name], check=True)
    raw = (home / name).read_bytes()
    if archive != "без суммы":
        (home / f"{name}.sha256").write_text(f"{hashlib.sha256(raw).hexdigest()}  {name}\n")
    if archive != "целый":
        (home / name).write_bytes(raw[:len(raw) // 2])
    bin_.mkdir()
    (bin_ / "docker").write_text('#!/bin/sh\necho "$(basename "$PWD") $*" >> "$LOG"\n')
    (bin_ / "docker").chmod(0o755)
    log = tmp_path / "log"
    subprocess.run(["bash"], input=blocks.pop(), text=True, cwd=home, capture_output=True, env=os.environ | {"PATH": f"{bin_}:{os.environ['PATH']}:/sbin", "LOG": str(log)})
    version = home / "daymoon/app/version"
    now = version.read_text(encoding="utf-8") if version.exists() else "никакой"
    if archive == "целый":
        assert now == "новая" and not (home / "daymoon/app/gone.py").exists() and log.read_text().split("\n")[0] == "daymoon compose up -d --build --wait"
    else:
        assert now == "старая" and not log.exists()


@pytest.mark.parametrize("script", [True, False])
@pytest.mark.parametrize("path", ["", "guide/", "privacy/"])
def test_old_english_addresses(chrome, path, script):
    """До 1.1 английские страницы лежали в en/. Ссылка оттуда приводит на место вместе с меткой и якорем, посещение одно."""
    with visit(chrome, java_script_enabled=script) as v:
        v.page.goto(f"{v.site}en/{path}?utm_source=old#windows")
        v.page.wait_for_url(v.site + path + ("?utm_source=old#windows" if script else ""))
        v.page.wait_for_load_state("networkidle")
        assert v.page.locator("html").get_attribute("lang") == "en" and v.page.locator("main").is_visible()
        if script:
            assert [(e["event"], e["properties"]["utm_source"], e["properties"]["$current_url"]) for e in v.events()] == [("$pageview", "old", v.site + path)]
    page = (ROOT / "en" / path / "index.html").read_text(encoding="utf-8")
    assert 'content="noindex"' in page and f'<link rel="canonical" href="{SITE}{path}">' in page


def test_privacy_page_names_every_event():
    """Новое событие в stats.js — повод дописать страницу о приватности и этот список."""
    listed = re.search(r"const EVENTS = \{(.*?)\n\};", (ROOT / "stats.js").read_text(encoding="utf-8"), re.S)[1]
    assert {n: set(re.findall(r'"([^"]+)"', f)) for n, f in re.findall(r"([$\w]+): \[(.*?)\]", listed)} == OWN


def build(folder, site=SITE, contact="data@example.org"):
    config = (folder / "config.js").read_text(encoding="utf-8")
    for name, value in (("SITE", site), ("CONTACT", contact)):
        config = re.sub(rf'{name} = "[^"]*"', f'{name} = "{value}"', config)
    (folder / "config.js").write_text(config, encoding="utf-8")
    return subprocess.run([sys.executable, folder / "i18n" / "build.py"], check=False, capture_output=True, encoding="utf-8")


def move(folder, site):
    """Переезд: поменять адрес в config.js и пересобрать."""
    assert (run := build(folder, site)).returncode == 0, run.stderr
    return {p.relative_to(folder).as_posix(): p.read_text(encoding="utf-8") for p in folder.rglob("*") if p.suffix in (".html", ".xml", ".md") or p.name == "CNAME"}


@pytest.fixture
def copy(tmp_path):
    return shutil.copytree(ROOT, tmp_path / "site", ignore=shutil.ignore_patterns(".*", "tests"))


def test_moving_the_site_is_one_line(copy):
    home, folder = "https://daymoon.site/", "https://asada19.github.io/otklik/"
    first = move(copy, folder)
    there = move(copy, home)
    assert there["CNAME"] == "daymoon.site" and "CNAME" not in first
    assert len(there) == 27 and not [name for name, text in there.items() if folder in text]
    for site, pages in ((home, there), (folder, first)):
        assert re.findall(r'href="([^"]+)"', pages["404.html"]) == [urlsplit(site).path + x for x in ("mark.svg", "style.css", *LANGS)]
        assert re.findall("<loc>(.*)</loc>", pages["sitemap.xml"]) == [site + x + path for path in ("", "guide/", "privacy/", "server/") for x in LANGS]
        for lang in LANGS:
            for path in ("", "guide/", "privacy/", "server/"):
                page = pages[f"{lang}{path}index.html"]
                assert f'<link rel="canonical" href="{site}{lang}{path}">' in page and f'<meta property="og:url" content="{site}{lang}{path}">' in page
                assert f'hreflang="x-default" href="{site}{path}">' in page and f'content="{site}media/og-{lang.strip("/") or "en"}.png">' in page
            assert '<a class="contact" href="mailto:data@example.org">data@example.org</a>' in pages[f"{lang}privacy/index.html"]
    assert move(copy, home) == there and move(copy, folder) == first  # второй раз ничего не портит, и вернуться можно так же


def test_build_fails_without_a_contact(copy):
    """Без почты страницы пишутся, чтобы их посмотреть, но сборка завершается ошибкой: на этом остановится и check.yml."""
    page = copy / "de" / "privacy" / "index.html"
    page.unlink()
    run = build(copy, contact="")
    assert run.returncode == 1 and "CONTACT" in run.stderr and page.is_file()
    assert (run := build(copy)).returncode == 0 and not run.stderr


def test_ready_to_publish():
    """Единственная проверка, которая остаётся красной, пока почта для вопросов о данных не вписана: выкладывать сайт рано."""
    contact = re.search(r'CONTACT = "([^"]*)"', (ROOT / "config.js").read_text(encoding="utf-8"))[1]
    assert "@" in contact, "впиши CONTACT в config.js и собери страницы: python3 i18n/build.py"
    for lang in LANGS:
        assert f'href="mailto:{contact}">{contact}</a>' in (ROOT / lang / "privacy" / "index.html").read_text(encoding="utf-8")


def test_the_move_is_finished():
    """Сайт живёт на своём домене: он и в CNAME, без которого отправка отвяжет домен, и на страницах, а прежнего адреса нет нигде.
    «Не считать меня» браузер помнит отдельно для каждого адреса, и страница о приватности говорит, что нажать надо ещё раз."""
    assert SITE == "https://daymoon.site/" and (ROOT / "CNAME").read_text(encoding="utf-8").split() == ["daymoon.site"]
    pages = [p for p in ROOT.rglob("*") if p.suffix in (".html", ".xml", ".md", ".js", ".css") and ".git" not in p.parts]
    assert len(pages) > 30 and not [p for p in pages if "github.io" in p.read_text(encoding="utf-8")]
    for lang in LANGS:
        text = (ROOT / lang / "privacy" / "index.html").read_text(encoding="utf-8")
        moved = re.search(r'<h3 id="site-off">.*?data-stats="on"', text, re.S)[0]
        assert moved.count("daymoon.site") == 1, lang


@pytest.mark.parametrize("lang", LANGS)
def test_telegram_goes_first(lang):
    """Порядок источников один на всех языках. LinkedIn последний: он выключен, пока его не включат."""
    first = ["channels", "hackernews", "linkedin"]
    guide = (ROOT / lang / "guide" / "index.html").read_text(encoding="utf-8")
    for mark in ('href="#', '<h2 id="'):
        assert re.findall(mark + "(channels|linkedin|hackernews)\"", guide) == first
    home = (ROOT / lang / "index.html").read_text(encoding="utf-8")
    names = {"channels": "Telegram", "linkedin": "LinkedIn", "hackernews": "Hacker News"}
    assert re.findall(r"<p><b>(Telegram|LinkedIn|Hacker News)\.</b>", home) == [names[x] for x in first]
    risks = re.search(r'<dl class="flows".*?</dl>', home, re.S)[0]
    assert re.findall(r"<dt>(Telegram|LinkedIn)</dt>", risks) == ["Telegram", "LinkedIn"]


def test_claude_line_goes_with_one_line(copy):
    """Claude Code в строке «Работает с» на главной можно убрать, удалив её в ru/index.html: переводы трогать не нужно."""
    home = copy / "ru" / "index.html"
    lines = home.read_text(encoding="utf-8").splitlines(keepends=True)
    kept = [x for x in lines if 'alt="Claude Code"></picture></li>' not in x]
    assert len(lines) - len(kept) == 1
    home.write_text("".join(kept), encoding="utf-8")
    pages = move(copy, "https://daymoon.site/")
    assert not [name for name, text in pages.items() if 'alt="Claude Code"></picture></li>' in text]


@pytest.mark.parametrize("base", ["/", "/otklik/"])
def test_works_on_a_domain_and_in_a_folder(chrome, copy, base):
    with visit(chrome, folder=copy, base=base, locale="ru-RU") as v:
        pages = move(copy, v.site)
        links = {urljoin(v.site + name.removesuffix("index.html"), x) for name, text in pages.items() if name.endswith(("html", "xml"))
                 for x in re.findall(r'(?:(?:href|src|srcset)="|<loc>|content="(?=http))([^"#<]+)', text)}
        own = {x for x in links if x.startswith(v.site)}
        assert len(own) == 71 and not [x for x in links - own if x.startswith("http://127")]  # 20 страниц, 35 картинок, 10 логотипов и 6 общих файлов
        assert [x for x in own if v.page.request.get(x).status != 200] == []
        p = v.page
        assert p.goto(f"{v.site}guide/nothing/here").status == 404
        assert p.locator("h1").evaluate("e => getComputedStyle(e).fontFamily").startswith("Onest")
        p.locator("a[lang=ru]").click()
        p.wait_for_url(v.site + "ru/")
        assert p.locator(".offer").count() == 0
        v.open("guide/").page.locator(".offer a").click()
        p.wait_for_url(v.site + "ru/guide/")
        p.wait_for_load_state("networkidle")
        assert [(e["event"], e["properties"]["$current_url"]) for e in v.events()] == [
            ("$pageview", v.site + "ru/"), ("$pageview", v.site + "guide/"), ("language", v.site + "guide/"), ("$pageview", v.site + "ru/guide/")]
