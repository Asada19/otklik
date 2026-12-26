"""Картинки для ссылок в мессенджерах, media/og*.png: первый экран собранных страниц: заголовок, три тихих дня и ответ.

    uv run --with playwright python i18n/og.py     после build.py, нужен установленный Chrome

Рисуем из самих страниц, поэтому слова на картинке всегда те же, что на сайте.
"""
from playwright.sync_api import sync_playwright

from build import LANGS, ROOT

CSS = """
body > :not(.top, main), main > :not(.hero), .top nav, .top .langs, .top .btn, .lead, .act, .quiet > :nth-child(-n+3) { display: none !important; }
html, body { height: 630px; overflow: hidden; }
.wrap { width: 1056px; }
.top { position: static; border: 0; } .top .wrap { height: 124px; } .top .brand { gap: 16px; } .top .brand b { font-size: 30px; }
.logo { width: 46px; height: 46px; border-radius: 12px; } .logo svg { width: 30px; height: 30px; }
.hero .wrap { grid-template-columns: 1fr 520px; gap: 48px; min-height: 0; height: 440px; padding: 0; } .hero h1 { font-size: 62px; }
.story { font-size: 20px; } .quiet > div { grid-template-columns: 104px 1fr; padding: 14px 0; } .quiet .t { font-size: 16px; }
.ping { padding: 24px 26px; } .ping .note-mark { width: 68px; height: 68px; border-radius: 17px; } .ping svg { width: 44px; height: 44px; }
.ping b { font-size: 26px; } .ping span { font-size: 17px; } .ping .ping-top + p { font-size: 20px; }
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
