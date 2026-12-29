"""Как сайт выглядит: то, что владелец однажды заметил глазами, здесь измерено, чтобы не вернулось.

    uv run --with playwright --with pytest python -m pytest tests/test_look.py -q
"""
import json
import re

import pytest
from test_stats import LANGS, ROOT, chrome, visit  # noqa: F401 — chrome это общая заготовка с браузером

WIDE = (1280, 1440, 1536, 1728, 1920)
BOX = "(q) => { const r = document.querySelector(q).getBoundingClientRect(); return {l: r.left, r: r.right, t: r.top, b: r.bottom}; }"


def still(chrome, lang, **look):  # noqa: F811
    return visit(chrome, reduced_motion="reduce", **look)


def size(page, width, height=900):
    page.set_viewport_size({"width": width, "height": height})
    page.evaluate("document.fonts.ready")


def test_the_main_tab_has_one_name():
    """Раньше вкладка называлась «Пульт». На русских и украинских страницах и в переводах этого слова больше нет."""
    old = re.compile(r"\bпульт(а|у|е|ом|і|ові)?\b", re.I)
    for lang in ("ru", "uk"):
        for file in (ROOT / lang).rglob("*.html"):
            assert not old.findall(file.read_text(encoding="utf-8")), file
    for file in (ROOT / "i18n").glob("*.json"):
        table = json.loads(file.read_text(encoding="utf-8"))
        assert not [x for pair in table.items() for x in pair if old.search(x)], file


@pytest.mark.parametrize("lang", LANGS)
def test_three_cards_are_equally_long(chrome, lang):  # noqa: F811
    """На обычных ширинах строк поровну, на остальных с тремя колонками разница не больше одной."""
    lines = """() => [...document.querySelectorAll('.three > div > p')].map(p => { const r = document.createRange(); r.selectNodeContents(p);
        return new Set([...r.getClientRects()].map(x => Math.round(x.top))).size; })"""
    with still(chrome, lang) as v:
        p = v.open(lang).page
        for width in (*WIDE, *range(961, 1280, 4)):
            size(p, width)
            got = p.evaluate(lines)
            assert len(got) == 3 and max(got) - min(got) <= (0 if width in WIDE else 1), (width, got)
        size(p, 1024)
        assert lang != "" or len(set(p.evaluate(lines))) == 1  # планшет лёжа: по-английски там было 5, 4 и 4


@pytest.mark.parametrize("lang", LANGS)
def test_third_card_calls_only_for_what_needs_you(chrome, lang):  # noqa: F811
    """Вакансию на 9 или 10 автопилот отправляет сам: писать на карточке, что она ждёт человека, нельзя. Оговорка об этом есть в инструкции."""
    with still(chrome, lang) as v:
        assert not re.search(r"\d", v.open(lang).page.locator("#call > p").inner_text())


@pytest.mark.parametrize("lang", LANGS)
def test_reply_stands_under_the_last_line(chrome, lang):  # noqa: F811
    """Карточка «Acme ответили» не касается последней строки и не торчит за колонку, а колонки первого экрана почти одной высоты."""
    with still(chrome, lang) as v:
        p = v.open(lang).page
        for width in (*WIDE, 1100, 900, 390):
            size(p, width)
            rows = p.locator(".quiet > div:visible").evaluate_all("all => all.map(e => [e.offsetHeight, getComputedStyle(e).borderBottomWidth, getComputedStyle(e).paddingBottom])")
            assert len({tuple(x[1:]) for x in rows}) == 1 and rows[-1][1] == "1px"  # у последней строки те же линия и отступ
            last, card, column, left = (p.evaluate(BOX, q) for q in (".quiet > :last-child", ".ping", ".story", ".say"))
            assert 20 <= card["t"] - last["b"] <= 28, width
            assert abs(card["l"] - column["l"]) < 1 and abs(card["r"] - column["r"]) < 1, width
            if width in WIDE:
                assert abs((left["b"] - left["t"]) - (column["b"] - column["t"])) < 60 and abs(left["t"] - column["t"]) < 32, width


@pytest.mark.parametrize("width", [1280, 390])
def test_reply_comes_without_a_jolt(chrome, width):  # noqa: F811
    """Покадрово: пока строки и карточка появляются, страница и соседние строки стоят на месте, карточка ни в одном кадре не заходит на строку."""
    with visit(chrome, viewport={"width": width, "height": 844}) as v:
        p = v.open("ru/").page
        frames = p.evaluate("""() => { const moving = document.getAnimations().filter(a => a.effect.target.closest('.story')), out = [];
            moving.forEach(a => a.pause());
            const rows = [...document.querySelectorAll('.quiet > div, .ping')], edge = q => document.querySelector(q).getBoundingClientRect();
            for (let at = 0; at <= 3400; at += 1000 / 60) {
              moving.forEach(a => { a.currentTime = at; });
              out.push({at, page: document.documentElement.scrollHeight, places: rows.map(e => e.offsetTop + ' ' + e.offsetHeight).join(), see: +getComputedStyle(document.querySelector('.ping')).opacity,
                gap: edge('.ping').top - edge('.quiet > :last-child').bottom, wide: document.documentElement.scrollWidth > innerWidth});
            }
            return out; }""")
        assert len({(f["page"], f["places"], f["wide"]) for f in frames}) == 1 and not frames[0]["wide"]
        assert min(f["gap"] for f in frames) > 16 and frames[0]["see"] == 0 and frames[-1]["see"] == 1
        assert abs(frames[-1]["gap"] - 24) < 1


@pytest.mark.parametrize("lang", LANGS)
def test_first_screen_says_one_thing_under_the_button(chrome, lang):  # noqa: F811
    """Под кнопкой одна короткая строка: бесплатно и какой нужен Mac. Полные требования внизу, у второй кнопки."""
    with still(chrome, lang) as v:
        p = v.open(lang).page
        said = p.locator(".act .fine:visible").all_inner_texts()
        assert len(said) == 1 and "Apple\xa0Silicon" in said[0]
        assert p.locator(".act .fine:visible").evaluate("e => e.getClientRects().length") == 1
        last = p.locator("#download").inner_text()
        assert "x86-64" in last and "Otklik" not in last
        assert "Otklik" in p.context.request.get(v.site + lang + "guide/").text()  # про установку поверх старой программы сказано в инструкции


@pytest.mark.parametrize("lang", LANGS)
def test_models_strip(chrome, lang):  # noqa: F811
    """Подпись и пять логотипов с названиями: на широком экране одной строкой с равными промежутками, на телефоне ровной сеткой три на два."""
    with still(chrome, lang) as v:
        p = v.open(lang).page
        names = p.locator(".models li")
        read = "all => all.map(e => (e.querySelector('img').alt + e.textContent).trim())"  # то, что услышит человек с программой чтения с экрана
        assert names.evaluate_all(read) == ["Claude Code", "Codex", "Gemini", "DeepSeek", "Ollama"]
        cells = "() => [...document.querySelectorAll('.models h2, .models li')].map(e => { const r = document.createRange(); r.selectNodeContents(e); const b = r.getBoundingClientRect(); return [b.left, b.right, b.bottom]; })"
        for width in WIDE:
            size(p, width)
            got, wrap = p.evaluate(cells), p.evaluate(BOX, ".models .wrap")
            gaps = [b[0] - a[1] for a, b in zip(got, got[1:], strict=False)]
            assert max(gaps) - min(gaps) < 2 and 60 < gaps[0] < 160, (width, gaps)
            assert abs(got[0][0] - wrap["l"]) < 1 and abs(got[-1][1] - wrap["r"]) < 1
        for width in (390, 360, 768):
            size(p, width)
            got = p.evaluate(cells)
            for a, b in zip(got[:3], got[3:], strict=True):
                assert abs(a[0] - b[0]) < 1 and b[2] > a[2]
            assert max(x[1] for x in got) <= width - 20


@pytest.mark.parametrize("lang", LANGS)
def test_drawn_window_looks_like_the_app(chrome, lang):  # noqa: F811
    """В нарисованном окне, как в «Простом» 1.2, вкладок нет: слева знак с названием, справа шестерёнка и выбор режима. Ничего не обрезано."""
    modes = {"": ["Simple", "Pro"], "ru/": ["Простой", "Профи"], "uk/": ["Простий", "Профі"], "es/": ["Simple", "Pro"], "de/": ["Einfach", "Pro"]}[lang]
    with still(chrome, lang) as v:
        p = v.open(lang).page
        assert p.locator(".win .mode p").all_inner_texts() == modes and not p.locator(".win .nav").count()
        for width in (*WIDE, *range(641, 1000, 20), 390, 360):
            size(p, width)
            win, gear, mode, logo = (p.evaluate(BOX, q) for q in (".win", ".tools > svg", ".win .mode", ".win-name .logo"))
            left = p.evaluate("""() => { const r = document.createRange(), name = document.querySelector('.win-name'); r.selectNodeContents(name);
                return name.offsetWidth ? r.getBoundingClientRect().right : document.querySelector('.dots').getBoundingClientRect().right; }""")
            assert width < 641 or logo["r"] - logo["l"] == 20, width
            assert left + 6 <= gear["l"] < gear["r"] < mode["l"] and 11 <= win["r"] - mode["r"] <= 17, width
            field, inside = (p.evaluate(BOX, q) for q in (".board.on .cmd", ".board.on .hush"))
            assert inside["b"] + 8 <= field["t"] and field["b"] <= win["b"] - 8, width
            assert p.locator(".board.on .pulse *, .board.on .hush b").evaluate_all("all => all.every(e => e.scrollWidth <= e.clientWidth + 1 || !e.clientWidth)"), width
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_logos_are_shown_as_the_companies_made_them(chrome, theme):  # noqa: F811
    """Логотипы лежат у нас, для каждой темы свой файл, пропорции не изменены, цвет стилями не перебит."""
    with still(chrome, "", color_scheme=theme) as v:
        got = v.open("ru/").page.locator(".models img").evaluate_all("""all => all.map(e => [e.currentSrc, e.naturalWidth / e.naturalHeight, e.offsetWidth / e.offsetHeight, e.width,
            getComputedStyle(e).filter + getComputedStyle(e).opacity + getComputedStyle(e).mixBlendMode])""")
        assert len(got) == 5
        for src, real, seen, width, paint in got:
            assert src.startswith(v.site + "media/models/") and ("-dark." in src) == (theme == "dark"), src
            assert abs(real - seen) / real < .04 and width > 20 and paint == "none1normal", (src, real, seen)
