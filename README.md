# Otklik

A desktop app for Mac, Windows and Linux. It reads public Telegram channels with jobs, scores every job against your resume, and prepares a message to the recruiter and a CV. It also fills in application forms on websites in a Chrome window and waits for your review before sending.

- Site: [English](https://asada19.github.io/otklik/en/), [Русский](https://asada19.github.io/otklik/), [Українська](https://asada19.github.io/otklik/uk/), [Español](https://asada19.github.io/otklik/es/), [Deutsch](https://asada19.github.io/otklik/de/)
- Download: https://github.com/Asada19/otklik/releases/latest
- Guide: https://asada19.github.io/otklik/en/guide/

Found a bug? [Tell us](https://github.com/Asada19/otklik/issues/new), in any language: what you did, what you saw, which system you use. Don’t attach your resume or model key, the page is public.

## По-русски

«Отклик» читает открытые Telegram-каналы с вакансиями, оценивает каждую вакансию под твоё резюме, готовит сообщение рекрутеру и CV. Формы на сайтах заполняет в окне Chrome и перед отправкой ждёт твоей проверки. Здесь лежат сайт и файлы для скачивания, [инструкция тут](https://asada19.github.io/otklik/guide/).

## Сайт

Посмотреть у себя: `python3 -m http.server` в этой папке.

Руками правим только русские страницы: `index.html`, `guide/index.html`, `site.js`. Перевод лежит в `i18n/<язык>.json`, ключ там — русская фраза. Папки `en`, `uk`, `es`, `de` пишет скрипт:

```
python3 i18n/build.py
```

Если фразе не хватает перевода, он скажет какой. Новый язык: файл `i18n/<язык>.json`, строка в `LANGS` в начале скрипта, ролик `media/demo-<язык>.mp4` с заставкой `.jpg` и картинка `media/og-<язык>.png`.
