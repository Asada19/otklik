"""Собрать страницы на других языках из русских, они в папке ru.

    python3 i18n/build.py          собрать; чего не хватает в переводе — напечатать и остановиться. Пока в config.js нет почты
                                   для вопросов о данных (CONTACT), страницы пишет, но завершается ошибкой: выкладывать рано
    python3 i18n/build.py keys     напечатать все русские фразы

Руками правим только папку ru. Английские страницы лежат в корне, остальные в /uk/, /es/, /de/, и все их пишет этот скрипт.
Перевод лежит в i18n/<язык>.json, ключ — русская фраза с тегами без атрибутов. Атрибуты (ссылки, классы) берутся из русской
страницы по порядку.
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
CONFIG = (ROOT / "config.js").read_text(encoding="utf-8")  # адрес сайта и почта записаны один раз, там
URL, CONTACT = (re.search(rf'{name} = "([^"]*)"', CONFIG)[1] for name in ("SITE", "CONTACT"))
LANGS = {"en": ("English", "EN", "en_GB"), "ru": ("Русский", "RU", "ru_RU"), "uk": ("Українська", "UA", "uk_UA"),
         "es": ("Español", "ES", "es_ES"), "de": ("Deutsch", "DE", "de_DE")}
PAGES = ("", "guide/", "privacy/", "server/")
MOVED = PAGES[:3]  # до версии 1.1 английские лежали в en/
INLINE = ("a", "b", "code", "span", "i")
RU = re.compile(r"[А-Яа-яЁё]")
TOKEN = re.compile(r"<!--.*?-->|<svg\b.*?</svg>|<[^>]+>", re.S)
ATTR = re.compile(r'\b(content|aria-label|alt|title)="([^"]*)"')
missing: dict[str, set] = {}
used: set[str] = set()


def translate(key: str, table: dict, lang: str) -> str:
    used.add(key)
    if key not in table:
        missing.setdefault(lang, set()).add(key)
    return table.get(key, key)


def unpaired(html: str) -> tuple[int, int] | None:
    """Место тега без пары: ссылку со значком внутри значок делит на части."""
    opened = []
    for m in re.finditer(r"<(/?)(\w+)[^>]*>", html):
        if not m[1]:
            opened.append(m)
        elif opened and opened[-1][2] == m[2]:
            opened.pop()
        else:
            return m.span()
    return opened[0].span() if opened else None


def phrase(html: str, table: dict, lang: str) -> str:
    """Фраза целиком, вместе со строчными тегами. Если текст только внутри тегов — каждый тег отдельно."""
    if not RU.search(html):
        return html
    if lone := unpaired(html):
        return phrase(html[:lone[0]], table, lang) + html[lone[0]:lone[1]] + phrase(html[lone[1]:], table, lang)
    body = html.strip()
    start = html.index(body)
    outside = re.sub(r"<(\w+)\b[^>]*>(?:(?!<\1\b).)*?</\1>", "", body, flags=re.S)
    if not RU.search(re.sub(r"<[^>]+>", "", outside)) and "<" in body:
        return html[:start] + re.sub(r"(<(\w+)\b[^>]*>)((?:(?!<\2\b).)*?)(</\2>)",
                                     lambda m: m[1] + phrase(m[3], table, lang) + m[4], body, flags=re.S) + html[start + len(body):]
    attrs: dict[str, list[str]] = {}
    for name, rest in re.findall(r"<(\w+)\b([^>]*)>", body):
        attrs.setdefault(name, []).append(rest)
    key = re.sub(r"<(\w+)\b[^>]*>", r"<\1>", body)
    out = translate(key, table, lang).replace("E-Mail", "E-\u2060Mail")  # иначе слово рвётся на строки по дефису
    if sorted(re.findall(r"<(\w+)>", out)) != sorted(n for n, v in attrs.items() for _ in v):
        sys.exit(f"{lang}: в переводе другие теги: {key}")
    return html[:start] + re.sub(r"<(\w+)>", lambda m: f"<{m[1]}{attrs[m[1]].pop(0)}>", out) + html[start + len(body):]


def page(html: str, table: dict, lang: str) -> str:
    out, run, at = [], "", 0
    for m in [*TOKEN.finditer(html), None]:
        run += html[at:m.start() if m else len(html)]
        tag = re.match(r"</?(\w+)", m[0]) if m else None
        if tag and tag[1] in INLINE:
            run += m[0]
        else:
            out.append(phrase(run, table, lang))
            run = ""
            if m:
                out.append(ATTR.sub(lambda a: f'{a[1]}="{translate(a[2], table, lang)}"' if RU.search(a[2]) else a[0], m[0]))
        at = m.end() if m else 0
    return "".join(out)


def order(html: str, lang: str) -> str:
    """Откуда вакансии: русским и украинцам сначала Telegram, остальным сначала LinkedIn и Hacker News. Куски отмечены в разметке."""
    return html if lang == "uk" else re.sub(r"(<!--telegram-->.*?)(<!--sites-->.*?)(?=<!--/sources-->)", r"\2\1", html, flags=re.S)


def folder(lang: str) -> str:
    return "" if lang == "en" else f"{lang}/"


def address(lang: str, path: str) -> str:
    return URL + folder(lang) + path


def switch(html: str, lang: str, path: str) -> str:
    """Выбор языка в шапке и ссылки на другие языки для поисковиков."""
    up = "../" * (folder(lang) + path).count("/")
    items = "".join(f'<a href="{up or "./"}{folder(c)}{path}" hreflang="{c}" lang="{c}"'
                    f'{" aria-current=true" if c == lang else ""}>{name}</a>' for c, (name, *_) in LANGS.items())
    menu = (f'<details class="langs"><summary aria-label="{LANGS[lang][0]}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/>'
            f'<path d="M3 12h18M12 3c3 3.2 3 14.8 0 18M12 3c-3 3.200-3 14.800 0 18"/></svg>{LANGS[lang][1]}</summary><div>{items}</div></details>')
    links = "\n".join([*(f'<link rel="alternate" hreflang="{c}" href="{address(c, path)}">' for c in LANGS),
                       f'<link rel="alternate" hreflang="x-default" href="{address("en", path)}">'])
    html = re.sub(r"<!--langs-->.*?<!--/langs-->", lambda _: f"<!--langs-->{menu}<!--/langs-->", html, flags=re.S)
    return re.sub(r"<!--langs-head-->.*?<!--/langs-head-->", lambda _: f"<!--langs-head-->\n{links}\n<!--/langs-head-->", html, flags=re.S)


def settle(html: str, path: str) -> str:
    """Адрес сайта в шапке русской страницы, как в config.js."""
    html = re.sub(r'((?:rel="canonical" href|property="og:url" content)=")[^"]*', rf"\g<1>{address('ru', path)}", html)
    html = re.sub(r'<a class="contact"[^>]*>[^<]*</a>', '<a class="contact" href="mailto:@">@</a>', html)  # адрес подставим в конце: от него не зависит перевод
    return re.sub(r'(property="og:image" content=")[^"]*', rf"\g<1>{URL}media/og-ru.png", html)


def lost(html: str) -> str:
    """404.html открывается по любому адресу, поэтому ссылки в ней от корня домена."""
    return re.sub(r'href="/(?:[^"/]+/)??((?:mark\.svg|style\.css|(?:ru|uk|es|de)/)?)"', rf'href="{urlsplit(URL).path}\1"', html)


def rebase(html: str, lang: str, path: str) -> str:
    """Чем страница отличается от русской, кроме слов: адрес, картинка для соцсетей, шрифты, а английская лежит на папку выше."""
    html = html.replace(address("ru", path), address(lang, path)).replace(f"{URL}media/og-ru.png", f"{URL}media/og-{lang}.png")
    html = html.replace('<html lang="ru">', f'<html lang="{lang}">')
    if lang == "en":
        html = re.sub(r'((?:href|src)=")\.\./((?:\.\./)*(?:mark\.svg|style\.css|site\.js|stats\.js|fonts/))', r"\1\2", html)
    # кириллица этим языкам не нужна: заранее её не грузим
    return html if lang == "uk" else re.sub(r'<link rel="preload"[^>]*-cyrillic\.woff2[^>]*>\n', "", html)


def moved(path: str) -> str:
    """Страница на прежнем месте английской, /en/: ведёт в корень, метки из ссылки и якорь сохраняет."""
    to = "../" * (path.count("/") + 1) + path
    return ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>Daymoon</title><meta name="robots" content="noindex">'
            f'<link rel="canonical" href="{address("en", path)}"><script>location.replace("{to}" + location.search + location.hash)</script>'
            f'<noscript><meta http-equiv="refresh" content="0; url={to}"></noscript></head>\n<body><a href="{to}">Daymoon</a></body></html>\n')


def main() -> None:
    sources = {path: settle((ROOT / "ru" / path / "index.html").read_text(encoding="utf-8"), path) for path in PAGES}
    if sys.argv[1:] == ["keys"]:
        for html in sources.values():
            page(re.sub(r"<!--langs-->.*?<!--/langs-->", "", html, flags=re.S), {}, "keys")
        print(json.dumps(sorted(used), ensure_ascii=False, indent=1))
        return
    made = {f"en/{path}index.html": moved(path) for path in MOVED}
    for lang in LANGS:
        if lang == "ru":
            made |= {f"ru/{path}index.html": switch(html, lang, path) for path, html in sources.items()}
            continue
        table = json.loads((ROOT / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))
        used.clear()
        for path, html in sources.items():
            bare = re.sub(r"<!--langs-->.*?<!--/langs-->", "<!--langs--><!--/langs-->", html, flags=re.S)
            made[f"{folder(lang)}{path}index.html"] = switch(rebase(order(page(bare, table, lang), lang), lang, path), lang, path)
        if extra := table.keys() - used:
            sys.exit(f"{lang}: лишние переводы: {sorted(extra)}")
    if missing:
        sys.exit("\n".join(f"{lang}: нет перевода: {x}" for lang, keys in missing.items() for x in sorted(keys)))
    made["sitemap.xml"] = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                           + "".join(f"<url><loc>{address(lang, path)}</loc></url>\n" for path in PAGES for lang in LANGS) + "</urlset>\n")
    made["404.html"] = lost((ROOT / "404.html").read_text(encoding="utf-8"))
    was = re.search(r"<loc>([^<]*)", (ROOT / "sitemap.xml").read_text(encoding="utf-8"))[1]  # прежний адрес сайта: корень в карте первый
    made["README.md"] = (ROOT / "README.md").read_text(encoding="utf-8").replace(was, URL)
    for name, text in made.items():
        text = text.replace('href="mailto:@">@</a>', f'href="mailto:{CONTACT}">{CONTACT or "…"}</a>')
        (ROOT / name).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / name).write_text(text, encoding="utf-8")
    host = urlsplit(URL).hostname
    if host.endswith("github.io"):
        (ROOT / "CNAME").unlink(missing_ok=True)
    else:  # по этому файлу GitHub Pages узнаёт, на каком домене показывать сайт. Он и сам его пишет, без перевода строки
        (ROOT / "CNAME").write_text(host, encoding="utf-8")
    print(f"Страниц: {sum(n.endswith('.html') for n in made)}, фраз: {len(used)}")
    if "@" not in CONTACT:
        sys.exit("Выкладывать рано: нет почты, куда писать об удалении данных. Впиши её в CONTACT в config.js и собери страницы ещё раз.\n"
                 "Сами страницы записаны, у себя их уже можно смотреть.")


if __name__ == "__main__":
    main()
