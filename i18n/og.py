"""Картинки для ссылок в мессенджерах, media/og*.png: заголовок и последний кадр сцены с собранных страниц.

    uv run --with playwright python i18n/og.py     после build.py, нужен установленный Chrome

Рисуем из самих страниц, поэтому слова и вид окна на картинке всегда те же, что на сайте.
"""
from playwright.sync_api import sync_playwright

from build import LANGS, ROOT

CSS = """
body > :not(.top, main), main > :not(.hero), .top nav, .top .langs, .top .btn, .pitch, .under, .desk .menubar, .desk .day, .desk .note { display: none !important; }
html, body { height: 630px; overflow: hidden; }
.wrap { width: 1056px; }
.top { position: static; } .top .wrap { height: 112px; } .top .brand { gap: 14px; } .top .brand img { width: 40px; height: 40px; } .top .brand b { font-size: 27px; }
.hero { padding: 0; } .hero h1 { max-width: none; font-size: 68px; }
.desk { margin-top: 36px; } .desk-in { height: 700px; overflow: visible; background: none; }
.win { top: 0; width: 748px; margin-left: -374px; transform: scale(1.412); transform-origin: top; }
"""

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1200, "height": 630}, color_scheme="dark", reduced_motion="reduce")
    for lang in LANGS:
        page.goto((ROOT / ("" if lang == "ru" else lang) / "index.html").as_uri())
        page.add_style_tag(content=CSS)
        page.evaluate("document.fonts.ready")
        page.screenshot(path=ROOT / "media" / f"og{'' if lang == 'ru' else '-' + lang}.png")
    browser.close()
