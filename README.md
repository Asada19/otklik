# Daymoon

A desktop app for Mac, Windows and Linux that hunts for jobs while you get on with your day. You set it up once: a model, a resume, your Telegram or email, a score threshold and a daily limit. Then it lives in the menu bar, looks for jobs on LinkedIn, in the monthly “Who is hiring?” thread on Hacker News and in public Telegram channels, scores each one against your resume and your rules, and prepares a message with a tailored CV. On autopilot it writes by itself to recruiters from Telegram channels and from job links you paste; everything else, you send. It lets you know when a recruiter replies, when a rare match turns up and when something breaks.

Before version 1.1 the app was called Otklik, so the repository still carries the old name.

- Site: [English](https://asada19.github.io/otklik/), [Русский](https://asada19.github.io/otklik/ru/), [Українська](https://asada19.github.io/otklik/uk/), [Español](https://asada19.github.io/otklik/es/), [Deutsch](https://asada19.github.io/otklik/de/)
- Download: https://github.com/Asada19/otklik/releases/latest
- Guide: https://asada19.github.io/otklik/guide/
- On your own server: https://asada19.github.io/otklik/server/

Found a bug? [Tell us](https://github.com/Asada19/otklik/issues/new), in any language: what you did, what you saw, which system you use. Don’t attach your resume or model key, the page is public.

## По-русски

Daymoon ищет работу в фоне, пока ты занят своим. Настраиваешь один раз: модель, резюме, Telegram или почта, порог оценки и лимит в день. Дальше он живёт в строке меню, ищет вакансии в открытых Telegram-каналах, на LinkedIn и в ежемесячной теме «Who is hiring?» на Hacker News, оценивает каждую по резюме и твоим правилам и готовит письмо с CV под вакансию. На автопилоте сам пишет рекрутерам из Telegram-каналов и по ссылкам, которые ты вставил, остальное отправляешь ты. Зовёт, когда рекрутер ответил, нашлась редкая вакансия или что-то сломалось. Здесь лежат сайт и файлы для скачивания, [инструкция тут](https://asada19.github.io/otklik/ru/guide/), а [здесь](https://asada19.github.io/otklik/ru/server/) про версию для своего сервера.

## Сайт

Посмотреть у себя: `python3 -m http.server` в этой папке.

Руками правим только русские страницы, они в папке `ru`. Стили, шрифты, `site.js` и `stats.js` общие для всех языков, слов в них нет. Адрес сайта записан один раз, в `config.js`: поменяв его, пересобери страницы. Скрипт поправит и `404.html`, и ссылки в этом файле, а для своего домена запишет `CNAME`. Там же почта для вопросов о данных (`CONTACT`): пока она пустая, скрипт пишет страницы, но завершается ошибкой, выкладывать сайт рано. Перевод лежит в `i18n/<язык>.json`, ключ там — русская фраза. Английские страницы лежат в корне, остальные в папках `uk`, `es`, `de`, и все их пишет скрипт:

```
python3 i18n/build.py
```

Если фразе не хватает перевода, он скажет какой. Он же пишет `sitemap.xml` и переадресацию в папке `en`: там английские страницы были до версии 1.1, на них ведут старые ссылки. Новый язык: файл `i18n/<язык>.json` и строка в `LANGS` в начале скрипта.

Картинки для ссылок в мессенджерах, `media/og-*.png`, снимаются с готовых страниц. Поменялся заголовок или сцена, обнови и их: `uv run --with playwright python i18n/og.py`.

Сайт рассказывает о последней версии, а кнопки ведут на `releases/latest`. Поэтому сначала выходит версия приложения, потом выкладывается сайт.

Живая сцена на первом экране собрана из разметки: в каких кадрах виден элемент, записано у него в `data-on`, длительность кадров лежит в `site.js`. Класс `on` в разметке отмечает последний кадр, его видят без скрипта и при выключенной анимации.

Посещения считает `stats.js` через PostHog: без cookie, без записи на устройство, только события из списка `EVENTS`. Ключ и адрес сервиса лежат в `config.js`; пустой ключ выключает всё, и с локального адреса тоже ничего не уходит. Поменялся список событий, поправь страницу о приватности. Библиотека лежит в `vendor` без изменений, как в npm (`posthog-js`, `dist/module.slim.no-external.js`). Проверка с заглушкой вместо PostHog:

```
uv run --with playwright --with pytest python -m pytest tests -q
```

Пока в `config.js` нет почты, красной остаётся одна проверка, `test_ready_to_publish`: сайт выкладывать рано. Как только почта вписана и страницы пересобраны, зелёными должны быть все.

Число каналов в сцене и в вопросах своё у языков: русскоязычным включаются и русские, и английские каналы, остальным только английские. Когда меняется каталог в приложении, эти числа пересчитываем.
