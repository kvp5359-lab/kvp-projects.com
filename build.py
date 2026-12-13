#!/usr/bin/env python3
"""Builds kvp-projects.com into docs/ (GitHub Pages serves that folder).

Reads content.json (texts) and the kvp registry ../spec/products.json (ids, feeds, paths), each product's CHANGELOG.md (and CHANGELOG.en.md when it has one) and the update feeds in
../updates (the newest released version → the download link). Run after a release or a change in content.json:
    python3 build.py
Products are found through the registry: ~/Проекты/kvp/<product>/<platform>/ (this folder is kvp/core/site).
The look — the design on claude.ai (canvas «kvp-projects.com»): white paper, dark ink, pencil frames drawn like
Dictum's pencil style (pencil.py).
"""
import datetime, email.utils, functools, html, json, os, re, shutil, subprocess, sys, urllib.parse
import xml.etree.ElementTree as ET

import pencil

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("SITE_OUT") or os.path.join(ROOT, "docs")   # SITE_OUT: a scratch build (publish.sh checks first)
DOMAIN = "kvp-projects.com"
RELEASES = "https://updates.kvp-projects.com/files"   # our server (core/server/updates-server.md); GitHub Releases is the archive
SPARKLE = "{http://www.andymatuschak.org/xml-namespaces/sparkle}"

T = {
    "ru": {
        "title": "kvp projects", "h1": "Маленькие программы,<br>которые экономят время",
        "lead": "Говорить вместо того, чтобы печатать. Находить скопированное неделю назад. Считать прямо в заметке. Для Mac, Windows, Android и браузера.",
        "updates": "Обновления", "rss": "RSS", "fresh": "Свежие обновления", "allUpdates": "Все обновления →",
        "updated": "Обновлено · {v}", "newIn": "Новое в {v}", "newInMac": "Новое в {v} для Mac", "gains": "Что даёт",
        "pricing": "Бесплатно и Pro", "freeList": "Бесплатно — всегда", "proList": "В Pro", "perMonth": "{p} в месяц",
        "perYear": "{p} в год", "buyPro": "Купить Pro", "inBundle": "Входит в набор «{name}»", "proFrom": "Pro от {p} в месяц",
        "updatesLead": "Что нового во всех программах — по датам. Обновления приходят сами: программа предложит их установить.",
        "subscribe": "Подписаться через RSS", "manualUpdate": "Как обновиться вручную", "filter": "Показать обновления", "allChip": "Все",
        "more": "+ ещё {n}", "details": "Подробнее и скачать", "appUpdates": "Все обновления {name}", "inRu": "",
        "rssTitle": "kvp projects — обновления", "rssDesc": "Новые версии программ kvp projects для Mac и Windows.",
        "download": "Скачать для Mac", "downloadWindows": "Скачать для Windows", "downloadAndroid": "Скачать для Android", "groups": {"apps": "Приложения", "extensions": "Расширения для браузера"}, "platformsLabel": "Платформы", "windowsUnsigned": "Windows может предупредить о новой программе: «Подробнее» → «Выполнить в любом случае»", "soon": "Скоро", "store": "Установить из Chrome Web Store",
        "chromeSoon": "Скоро в Chrome Web Store", "requires": "{min} или новее",
        "beta": "Бета", "betaNote": "Бета-версия: приложение активно развивается, возможности ещё добавляются.",
        "version": "Версия {v}", "features": "Что умеет", "changes": "Что нового", "changesMac": "Что нового в версии для Mac", "older": "Предыдущие версии",
        "all": "Все программы", "noEn": "", "langSwitch": "English", "next": "Скоро — {list}.",
        "notFound": "Такой страницы нет", "home": "На главную", "author": "Кирилл Прудников", "contact": "Написать мне",
        "activateTitle": "Активация лицензии", "activateLead": "Нажми кнопку — приложение откроется, и ключ вставится сам. Если приложения на этом компьютере нет, скачай его и нажми кнопку ещё раз или скопируй ключ и вставь вручную.",
        "openIn": "Открыть {name}", "copy": "Скопировать ключ", "copied": "Скопировано", "copyManually": "Ключ выделен — нажми {shortcut}",
        "noKey": "В ссылке нет ключа или он повреждён — открой ссылку из письма ещё раз.",
        "unknownApp": "Ссылка указывает на приложение, которого я не знаю. Выбери своё приложение ниже.",
        "paste": "Вручную: {path}", "downloadApp": "страница {name}",
        "uiRuOnly": "Интерфейс: только русский", "privacy": "Конфиденциальность",
        "uninstall": "Как удалить", "uninstallMac": "Как удалить версию для Mac", "uninstallMenu": "В приложении: меню {name} → «Удалить {name}…» (или {settings}).",
        "uninstallSettings": "Настройки → О программе", "uninstallKeepLabel": "Оставить мои данные и настройки",
        "uninstallKeep": "Собираешься вернуться — поставь галочку «{label}»: поставишь {name} снова, и всё будет на месте.",
        "uninstallSince": "Эта кнопка есть в версиях новее {v}.", "uninstallFrom": "Эта кнопка есть с версии {v}.",
        "uninstallManual": "Вручную (для старых версий)",
        "uninstallManualLead": "Открой Терминал, вставь строку и нажми Return. Она закроет {name} и удалит его вместе с данными.",
        "copyCmd": "Скопировать", "copiedCmd": "Скопировано",
    },
    "en": {
        "title": "kvp projects", "h1": "Small apps<br>that save you time",
        "lead": "Speak instead of typing. Find what you copied a week ago. Do the math right in your notes. For Mac, Windows, Android and the browser.",
        "updates": "Updates", "rss": "RSS", "fresh": "Latest updates", "allUpdates": "All updates →",
        "updated": "Updated · {v}", "newIn": "New in {v}", "newInMac": "New in {v} for Mac", "gains": "What you get",
        "pricing": "Free and Pro", "freeList": "Free — always", "proList": "In Pro", "perMonth": "{p} a month",
        "perYear": "{p} a year", "buyPro": "Buy Pro", "inBundle": "Part of the «{name}» bundle", "proFrom": "Pro from {p} a month",
        "updatesLead": "What’s new in every app, by date. Updates arrive on their own: the app offers to install them.",
        "subscribe": "Subscribe via RSS", "manualUpdate": "How to update by hand", "filter": "Show updates", "allChip": "All",
        "more": "+ {n} more", "details": "Details and download", "appUpdates": "All {name} updates", "inRu": "in Russian",
        "rssTitle": "kvp projects — updates", "rssDesc": "New versions of kvp projects apps for Mac and Windows.",
        "download": "Download for Mac", "downloadWindows": "Download for Windows", "downloadAndroid": "Download for Android", "groups": {"apps": "Apps", "extensions": "Browser extensions"}, "platformsLabel": "Platforms", "windowsUnsigned": "Windows may warn about a new program: “More info” → “Run anyway”", "soon": "Coming soon", "store": "Add from Chrome Web Store",
        "chromeSoon": "Coming soon to Chrome Web Store", "requires": "{min} or later",
        "beta": "Beta", "betaNote": "Beta: the app is in active development, more is on the way.",
        "version": "Version {v}", "features": "Features", "changes": "What’s new", "changesMac": "What’s new on Mac", "older": "Earlier versions",
        "all": "All apps", "noEn": "The change history is in Russian.", "langSwitch": "Русский",
        "next": "Coming next: {list}.", "notFound": "Page not found", "home": "Home", "author": "Kirill Prudnikov", "contact": "Contact me",
        "activateTitle": "License activation", "activateLead": "Press the button — the app opens and the key goes in by itself. If the app isn’t on this computer, download it and press the button again, or copy the key and paste it yourself.",
        "openIn": "Open {name}", "copy": "Copy Key", "copied": "Copied", "copyManually": "The key is selected — press {shortcut}",
        "noKey": "There’s no key in this link, or it’s damaged — open the link from the email again.",
        "unknownApp": "This link points to an app I don’t know. Choose your app below.",
        "paste": "By hand: {path}", "downloadApp": "{name} page",
        "uiRuOnly": "Interface: Russian only", "privacy": "Privacy",
        "uninstall": "How to uninstall", "uninstallMac": "How to uninstall on Mac", "uninstallMenu": "In the app: {name} menu → «Uninstall {name}…» (or {settings}).",
        "uninstallSettings": "Settings → About", "uninstallKeepLabel": "Keep my data and settings",
        "uninstallKeep": "Planning to come back? Tick «{label}» — install {name} again and everything will be there.",
        "uninstallSince": "This is in versions newer than {v}.", "uninstallFrom": "This is in version {v} and later.",
        "uninstallManual": "By hand (for older versions)",
        "uninstallManualLead": "Open Terminal, paste the line and press Return. It quits {name} and deletes it along with its data.",
        "copyCmd": "Copy", "copiedCmd": "Copied",
    },
}
WINDOWS_NAMES = {"10.0.19041": "Windows 10 2004"}
ANDROID_NAMES = {"33": "Android 13"}   # the registry's minOS (API level) → what people know
# Small grey marks on a card (one line per platform, in this order), Simple Icons (CC0) for the brands, Windows drawn here.
PLATFORM_ICONS = {
    "mac": "M12.152 6.896c-.948 0-2.415-1.078-3.96-1.04-2.04.027-3.91 1.183-4.961 3.014-2.117 3.675-.546 9.103 1.519 12.09 1.013 1.454 2.208 3.09 3.792 3.039 1.52-.065 2.09-.987 3.935-.987 1.831 0 2.35.987 3.96.948 1.637-.026 2.676-1.48 3.676-2.948 1.156-1.688 1.636-3.325 1.662-3.415-.039-.013-3.182-1.221-3.22-4.857-.026-3.04 2.48-4.494 2.597-4.559-1.429-2.09-3.623-2.324-4.39-2.376-2-.156-3.675 1.09-4.61 1.09zM15.53 3.83c.843-1.012 1.4-2.427 1.245-3.83-1.207.052-2.662.805-3.532 1.818-.78.896-1.454 2.338-1.273 3.714 1.338.104 2.715-.688 3.559-1.701",
    "windows": "M0 0h11.4v11.4H0zM12.6 0H24v11.4H12.6zM0 12.6h11.4V24H0zM12.6 12.6H24V24H12.6z",
    "android": "M18.4395 5.5586c-.675 1.1664-1.352 2.3318-2.0274 3.498-.0366-.0155-.0742-.0286-.1113-.043-1.8249-.6957-3.484-.8-4.42-.787-1.8551.0185-3.3544.4643-4.2597.8203-.084-.1494-1.7526-3.021-2.0215-3.4864a1.1451 1.1451 0 0 0-.1406-.1914c-.3312-.364-.9054-.4859-1.379-.203-.475.282-.7136.9361-.3886 1.5019 1.9466 3.3696-.0966-.2158 1.9473 3.3593.0172.031-.4946.2642-1.3926 1.0177C2.8987 12.176.452 14.772 0 18.9902h24c-.119-1.1108-.3686-2.099-.7461-3.0683-.7438-1.9118-1.8435-3.2928-2.7402-4.1836a12.1048 12.1048 0 0 0-2.1309-1.6875c.6594-1.122 1.312-2.2559 1.9649-3.3848.2077-.3615.1886-.7956-.0079-1.1191a1.1001 1.1001 0 0 0-.8515-.5332c-.5225-.0536-.9392.3128-1.0488.5449zm-.0391 8.461c.3944.5926.324 1.3306-.1563 1.6503-.4799.3197-1.188.0985-1.582-.4941-.3944-.5927-.324-1.3307.1563-1.6504.4727-.315 1.1812-.1086 1.582.4941zM7.207 13.5273c.4803.3197.5506 1.0577.1563 1.6504-.394.5926-1.1038.8138-1.584.4941-.48-.3197-.5503-1.0577-.1563-1.6504.4008-.6021 1.1087-.8106 1.584-.4941z",
    "chrome": "M12 0C8.21 0 4.831 1.757 2.632 4.501l3.953 6.848A5.454 5.454 0 0 1 12 6.545h10.691A12 12 0 0 0 12 0zM1.931 5.47A11.943 11.943 0 0 0 0 12c0 6.012 4.42 10.991 10.189 11.864l3.953-6.847a5.45 5.45 0 0 1-6.865-2.29zm13.342 2.166a5.446 5.446 0 0 1 1.45 7.09l.002.001h-.002l-5.344 9.257c.206.01.413.016.621.016 6.627 0 12-5.373 12-12 0-1.54-.29-3.011-.818-4.364zM12 16.364a4.364 4.364 0 1 1 0-8.728 4.364 4.364 0 0 1 0 8.728Z",
}
MAIL_AT = {"ru": "собака", "en": "at"}   # the address without JavaScript; with it assets/site.js writes the real one
WINDOWS_HELP = {
    "ru": {"title": "{name} для Windows", "changes": "Что нового в версии для Windows",
           "warning": "При первой установке Windows может показать синее окно «Система Windows защитила ваш компьютер»: программа новая, и у неё пока нет сертификата издателя. Нажми «Подробнее», проверь, что файл называется {file}-…-setup.exe и скачан с этого сайта, затем нажми «Выполнить в любом случае». Обновления приходят из самой программы, и каждое она сама проверяет по подписи.",
           "license": "Лицензия: {path}.",
           "remove": "Как удалить: Параметры → Приложения → Установленные приложения → {name} → Удалить. {keeps}",
           "problem": "Если что-то пошло не так: Настройки → О программе → Журнал → «Открыть папку» (или {log}). Пришли файл журнала и версию Windows на {mail}: снимков и текстов в журнале нет.",
           "update": "Обновление не приходит само: {link}."},
    "en": {"title": "{name} for Windows", "changes": "What’s new on Windows",
           "warning": "On first install Windows may show a blue “Windows protected your PC” window: the app is new and has no publisher certificate yet. Press “More info”, check that the file is named {file}-…-setup.exe and came from this site, then press “Run anyway”. Updates come from within the app, and it checks each one’s signature itself.",
           "license": "License: {path}.",
           "remove": "To uninstall: Settings → Apps → Installed apps → {name} → Uninstall. {keeps}",
           "problem": "If something goes wrong: Settings → About → Log → “Open folder” (or {log}). Send the log file and your Windows version to {mail}: it holds no captures or texts.",
           "update": "No update coming on its own? {link}."},
}
# An Android page besides the button: installing a file from the site (Android asks once to allow its source; Google Play
# Protect may warn about an app from outside the store), removing, what to do when something breaks.
ANDROID_HELP = {
    "ru": {"title": "{name} для Android", "changes": "Что нового в версии для Android",
           "install": "Как поставить: нажми «Скачать для Android» на телефоне и открой скачанный файл {file}-….apk. Android один раз попросит разрешить установку из браузера: «Настройки» → «Разрешить из этого источника», затем «Назад» и «Установить». Если Google Play Защита предупредит о незнакомом приложении, нажми «Подробнее» → «Всё равно установить»: приложения нет в Google Play, поэтому телефон его не знает.",
           "updates": "Обновления приходят из самого приложения: оно скачивает новую версию с этого сайта и перед установкой проверяет подпись файла. Android попросит подтвердить установку.",
           "remove": "Как удалить: Настройки → Приложения → {name} → Удалить. Данные на телефоне Android удалит вместе с приложением; то, что синхронизировано, останется в твоей учётной записи kvp.",
           "problem": "Если что-то пошло не так, напиши мне на {mail}: укажи модель телефона, версию Android и версию приложения."},
    "en": {"title": "{name} for Android", "changes": "What’s new on Android",
           "install": "To install: press “Download for Android” on the phone and open the downloaded {file}-….apk file. Android asks once to allow installing from the browser: “Settings” → “Allow from this source”, then “Back” and “Install”. If Google Play Protect warns about an unknown app, press “More details” → “Install anyway”: the app isn’t on Google Play, so the phone doesn’t know it.",
           "updates": "Updates come from within the app: it downloads the new version from this site and checks the file’s signature before installing. Android asks you to confirm the install.",
           "remove": "To uninstall: Settings → Apps → {name} → Uninstall. Android removes the data on the phone along with the app; what’s synced stays in your kvp account.",
           "problem": "If something goes wrong, write to me at {mail}: mention the phone model, the Android version and the app’s version."},
}
# The manual update page (/update/, /en/update/). Mac: the app is one bundle, its data lives elsewhere. Windows: core/release/windows/installer/kvp-installer.nsh
# swaps only the app's folder, data and the license are outside it (%LOCALAPPDATA%\\<App>, %APPDATA%\\<App>, %LOCALAPPDATA%\\kvp-projects).
UPDATE_HELP = {
    "ru": {
        "title": "Как обновиться вручную",
        "lead": "Обычно программа сама предлагает новую версию. Если этого не происходит или обновление не ставится, поставь новую версию поверх старой: твои данные и лицензия останутся на месте.",
        "where": ("Где взять новую версию", ["Открой страницу своей программы и нажми кнопку «Скачать»: там всегда последняя версия. {apps}",
                                             "<b>Старую версию сначала не удаляй:</b> кнопка «Удалить» в программе может убрать и твои данные."]),
        "mac": ("На Mac", ["Закрой программу.", "Открой скачанный файл .dmg.", "Перетащи значок программы в папку «Программы» и нажми «Заменить»."],
                "Настройки, данные и лицензия лежат отдельно от самой программы, поэтому никуда не денутся. Разрешения macOS тоже останутся: подпись у новой версии та же. Если система всё же спросит, разреши снова."),
        "windows": ("На Windows", ["Запусти скачанный файл …-setup.exe. Права администратора не нужны.",
                                   "Если появится синее окно «Система Windows защитила ваш компьютер»: нажми «Подробнее», проверь, что файл скачан с этого сайта и его имя заканчивается на -setup.exe, затем нажми «Выполнить в любом случае». У программы пока нет сертификата издателя, поэтому Windows предупреждает.",
                                   "Установщик сам закроет программу и поставит новую версию на место старой."],
                    "Данные, настройки и лицензия лежат в другой папке, поэтому останутся. Если установить не получилось, установщик скажет об этом, а прежняя версия продолжит работать."),
        "android": ("На Android", ["Открой страницу программы на телефоне и нажми «Скачать для Android».", "Открой скачанный файл …apk и нажми «Обновить»."],
                    "Данные останутся: новая версия ставится поверх старой с той же подписью. Если Android скажет, что приложение не может быть обновлено, напиши мне, не удаляй старое: вместе с ним удалятся и данные на телефоне."),
        "chrome": ("Расширения для браузера", ["Их обновляет сам Chrome, ничего скачивать не нужно."]),
        "help": ("Не получилось", ["Напиши мне: {mail}. Укажи программу, её версию и систему."]),
    },
    "en": {
        "title": "How to update by hand",
        "lead": "Normally an app offers the new version by itself. If it doesn’t, or the update won’t install, put the new version over the old one: your data and license stay where they are.",
        "where": ("Where to get the new version", ["Open your app’s page and press the download button: it’s always the latest version. {apps}",
                                                   "<b>Don’t uninstall the old version first:</b> the app’s Uninstall button can remove your data too."]),
        "mac": ("On a Mac", ["Quit the app.", "Open the downloaded .dmg file.", "Drag the app’s icon to the Applications folder and press “Replace”."],
                "Settings, data and the license are kept apart from the app itself, so they stay. macOS permissions stay too: the new version has the same signature. If the system asks anyway, allow it again."),
        "windows": ("On Windows", ["Run the downloaded …-setup.exe file. No administrator rights needed.",
                                   "If a blue “Windows protected your PC” window appears: press “More info”, check that the file came from this site and its name ends in -setup.exe, then press “Run anyway”. The app has no publisher certificate yet, so Windows warns about it.",
                                   "The installer closes the app by itself and puts the new version in place of the old one."],
                    "Data, settings and the license live in another folder, so they stay. If installing fails, the installer says so and the previous version keeps working."),
        "android": ("On Android", ["Open the app’s page on the phone and press “Download for Android”.", "Open the downloaded …apk file and press “Update”."],
                    "Your data stays: the new version installs over the old one with the same signature. If Android says the app can’t be updated, write to me, don’t uninstall the old one: its data on the phone would go with it."),
        "chrome": ("Browser extensions", ["Chrome updates them by itself, there’s nothing to download."]),
        "help": ("Didn’t work", ["Write to me: {mail}. Mention the app, its version and your system."]),
    },
}
PLATFORM = {"mac": "macOS", "chrome": "Chrome", "windows": "Windows", "linux": "Linux", "ios": "iOS", "android": "Android"}

# The privacy page (/privacy/, /en/privacy/). Keep it true to the code: every network request the apps make is here.
PRIVACY = {
    "ru": {
        "title": "Конфиденциальность",
        "lead": "Коротко: мои приложения работают на твоём компьютере и ничего о тебе не собирают. Ниже — всё, что они отправляют в интернет, и зачем.",
        "sections": [
            ("Твои данные остаются на компьютере", [
                "Заметки, история буфера обмена, снимки и записи экрана, диктовки, тексты и настройки хранятся только на твоём компьютере. Я их не вижу и никуда не загружаю."]),
            ("Отчёты об ошибках — по желанию", [
                "Если в приложении что-то сломалось, оно может отправить отчёт, чтобы я нашёл и исправил ошибку. Отчёты отправляются только с твоего согласия: приложение спрашивает об этом при первом запуске, а выключить их можно в настройках в любой момент.",
                "На Mac в отчёте — версия приложения и macOS, сведения о Mac (процессор, память, свободное место) и служебные записи о том, что происходило перед ошибкой. Твоих текстов, диктовок, файлов, снимков и ключей там нет; путь к твоей домашней папке заменяется на «~».",
                "Отчёт идёт через мой сервер reports.kvp-projects.com в сервис Sentry (данные хранятся в ЕС). Мой сервер не передаёт дальше твой IP-адрес, а Sentry настроен IP-адреса не хранить."]),
            ("Обновления и лицензия", [
                "Раз в день приложение проверяет, нет ли новой версии, и читает файл с правилами лицензий на updates.kvp-projects.com. Это обычное скачивание файла: о тебе и о том, как ты пользуешься приложением, ничего не отправляется. Как и любой сайт, сервер видит адрес, с которого пришёл запрос. Новая версия ставится только с твоего согласия, автоматическую проверку можно выключить в настройках. Сами файлы приложений скачиваются оттуда же — с моего сервера; журнал обращений к нему не ведётся.",
                "Лицензионный ключ содержит почту, на которую он выдан, и проверяется прямо на компьютере, без связи с сервером. В ссылке активации ключ стоит после знака «#» — браузер не отправляет эту часть адреса на сервер.",
                "Версии для Windows устроены так же: данные хранятся на компьютере, отчёты об ошибках отправляются только с твоего согласия (в них версия Windows и сведения о компьютере, без снимков, текстов и имён файлов), а обновления проверяются и скачиваются с того же сервера. Подпись обновления программа проверяет сама перед установкой."]),
            ("Android и учётная запись kvp", [
                "Dictum и Note Calc для Android хранят твои данные на телефоне. Обновления они проверяют и скачивают с updates.kvp-projects.com и перед установкой сами проверяют подпись файла. Note Calc отправляет отчёты об ошибках только с твоего согласия, как на компьютере; Dictum для Android отчётов не отправляет.",
                "<b>Учётная запись kvp — по желанию.</b> Войти можно кодом из письма или через Google. Письмо с кодом отправляет сервис Resend (ЕС). При входе через Google он передаёт твою почту и имя, они хранятся в учётной записи. Учётная запись нужна для синхронизации и чтобы ключ подписки приходил сам.",
                "<b>Синхронизация.</b> Если ты вошёл, синхронизируемые данные хранятся в твоей учётной записи в Supabase (сервер во Франкфурте) и доступны только тебе: у Note Calc — заметки (без картинок и файлов), у Dictum — сценарии, обработки, словарь, История и записи без звука, а ещё название и версия приложения на каждом устройстве, у Cliplark — история буфера обмена и списки. Удалить учётную запись вместе с этими данными — напиши мне.",
                "<b>Cliplark</b> шифрует историю и списки на твоих устройствах ключом, который на сервер не уходит никогда: в Supabase лежит только шифр, а видно там лишь размер и время изменения каждой записи. Новое устройство получает ключ от твоего же — по QR-коду или коду для ввода. Чтобы телефон сразу узнал о новой копии, мой сервер шлёт ему через Firebase Cloud Messaging (Google) пустой сигнал без содержимого; для этого в учётной записи хранится адрес телефона для сигналов, при выходе он стирается. <b>Cliplark для Android</b> хранит историю на телефоне и в фоне буфер не читает: копия попадает в историю, когда ты открываешь приложение, жмёшь плитку «Сохранить буфер» или «Поделиться». Если ты сам включишь «Сохранять копии сами» (только версия с сайта), приложение через Спецвозможности замечает только нажатие «Копировать» и системную плашку «Скопировано» — остальное на экране не сохраняет и никуда не отправляет. Отчётов об ошибках приложение не отправляет, обновления проверяет и скачивает с updates.kvp-projects.com.",
                "<b>Dictum для Android</b> распознаёт речь средствами самого телефона, без отправки звука. Если ты сам выберешь облачное распознавание или обработку ИИ со своим ключом, запись или текст уходят выбранному сервису, как на Mac.",
                "<b>LanguageApp для Android</b> хранит записи, фразы, словарь, книги и разговоры на телефоне; речь при записи распознаёт сам телефон, перевод без нейросети делает переводчик Google на телефоне (языковые модели он один раз скачивает у Google). Разбор записей, перевод при чтении, «Слова по теме», фразы для тренировки и тексты для чтения, которые пишет нейросеть (туда уходят выбранные тема, жанр, объём и грамматика, а у своей темы — до 8 её слов из твоего словаря; столько же слов уходит и в разговор), переводчик и разговор работают через нейросеть одним из двух способов, выбор — «Ещё → Настройки → Нейросеть». <b>Свой ключ:</b> текст уходит в выбранный тобой сервис (например, OpenAI, Anthropic или Google Gemini) с твоим ключом и по его правилам, а в разговоре голос идёт в Google Gemini. <b>Сервис kvp</b> (по подписке): текст уходит через мой сервер api.kvp-projects.com к нейросети, которую выбрал я (сейчас Google Gemini, а для знаков препинания в облачном распознавании — Cerebras), голос в разговоре — в Google Gemini по короткому ключу от моего сервера, а облачное распознавание записей и речи — в Soniox; ключ нейросети хранится только на сервере, он считает лишь число запросов и минут, сами тексты не сохраняет — кроме разбора кусков книг из каталога: такой разбор общий для всех читателей этой книги и хранится без связи с тобой. Если ты вошёл и есть подписка, записи, фразы, словарь, книги, темы и разговоры сохраняются в твоей учётной записи (Supabase, Франкфурт), не больше 1 ГБ; звук записей туда не уходит. Каталог в «Чтении» сам забирает списки и тексты с открытых библиотек: истории — с global-asp.github.io (Global Storybooks), книги — через поиск на моём сервере api.kvp-projects.com (копия открытого каталога Project Gutenberg; запросы не записываются), а если он не ответил — через gutendex.com, файлы книг и обложки — с gutenberg.org или его зеркала gutenberg.pglaf.org; туда уходят только язык и строка поиска, о тебе ничего, и книги из каталога слова переводит телефон, без нейросети; готовый общий разбор книги из каталога приложение берёт с api.kvp-projects.com — туда уходят только отпечаток (хеш) куска книги, номер книги в каталоге и твой родной язык, чтобы показать, сколько книги разобрано. Видео с YouTube (по ссылке или «Поделиться») телефон сам спрашивает у youtube.com: туда уходит только номер ролика, а обратно приходят его название, обложка с i.ytimg.com и субтитры; сам ролик не скачивается, мой сервер в этом не участвует. «Слушать текст» читает голосом телефона на самом телефоне; «живой» голос делает Google Gemini: со своим ключом текст предложений уходит туда напрямую, по подписке — через мой сервер api.kvp-projects.com (он считает только число знаков и текст не сохраняет); готовый звук хранится на телефоне. «Аудиофайл» (голосовое, подкаст) по подписке распознаётся целиком: сжатый звук уходит через мой сервер api.kvp-projects.com в Soniox, текст возвращается, и файл с текстом тут же удаляются у Soniox; на сервере ничего не хранится. Без подписки файл распознаёт сам телефон. «Поделиться» файлом отправляет книгу, тему или слова тем способом, который ты выбрал (почта, мессенджер), — без моего сервера. Друзьям внутри приложения (нужен вход в учётную запись, подписка не нужна) посылка уходит через твою учётную запись в Supabase (Франкфурт) и хранится там, пока друг её не заберёт, но не дольше 30 дней; друг видит твою почту, ты — его, приложение раз в 15 минут спрашивает, нет ли новых посылок. Отчётов об ошибках приложение не отправляет, обновления проверяет и скачивает с updates.kvp-projects.com.",
                "<b>Привычки для Android</b> хранят привычки, отметки и слова для заданий на телефоне. Напоминания, блокировка экрана и задания работают на самом телефоне, без сети. Если ты выберешь календарь в настройках, привычки записываются в календари телефона, а их синхронизирует с Google сам Google Календарь; события твоих календарей приложение только читает, чтобы показать их рядом с привычками, и никуда не отправляет. Если ты вошёл, привычки, отметки и слова сохраняются в твоей учётной записи (Supabase, Франкфурт). <b>Семья:</b> если ты подключил родителя кодом с телефона, он видит твои привычки и отметки и может добавлять тебе привычки; связь отключает любой из вас. Отчётов об ошибках приложение не отправляет, обновления проверяет и скачивает с updates.kvp-projects.com.",
                "<b>Blockset</b> хранит раскладку — режимы, страницы, блоки — на телефоне. Счётчики на значках он берёт из уведомлений, только если ты дашь доступ к ним: считает их число по приложениям, сам текст не читает и никуда не отправляет. Поиск находит контакты и настройки на самом телефоне; запрос в интернете открывает браузер с выбранным поисковиком. История запусков и поиска остаётся на телефоне. Если ты вошёл, режимы, страницы и настройки сохраняются в твоей учётной записи (Supabase, Франкфурт); виджеты и история туда не уходят. Отчётов об ошибках приложение не отправляет, обновления проверяет и скачивает с updates.kvp-projects.com.",
                "<b>Волейбол</b> работает только с учётной записью kvp. Компании, игроки, игровые дни, матчи и счёт хранятся в Supabase (сервер во Франкфурте) и видны всем участникам твоей компании; твоя почта им не показывается. Версия с сайта проверяет и скачивает обновления с updates.kvp-projects.com, как остальные приложения; версия из Google Play обновляется через Play. Отчётов об ошибках не отправляет. <b>Удалить учётную запись</b> можно прямо в приложении: «Аккаунт» → «Удалить аккаунт» — учётная запись kvp и твоё членство в компаниях удаляются сразу; или напиши мне. Игроки и матчи останутся у компании."]),
            ("Что отправляют отдельные приложения", [
                "<b>Dictum.</b> По умолчанию речь распознаётся прямо на Mac; модели для этого один раз скачиваются с сайта Hugging Face. Если ты выберешь облачное распознавание (OpenAI, Groq, Deepgram, ElevenLabs) или обработку текста ИИ (Anthropic, OpenAI, Groq), запись или текст уходят в выбранный тобой сервис с твоим собственным ключом и по его правилам. Ollama, LM Studio и модель Apple работают на твоём Mac. Встроенное распознавание Apple работает по правилам Apple.",
                "<b>Textum.</b> ИИ-действия отправляют выделенный текст и команду в Anthropic (Claude) с твоим собственным ключом — или обрабатывают его моделью Apple прямо на Mac. Для пересчёта валют загружаются курсы с open.er-api.com — без твоих данных.",
                "<b>Note Calc.</b> Для валют загружает курсы с open.er-api.com — без твоих данных.",
                "<b>Shotlark для Mac.</b> Имя файла по содержимому скриншота придумывает модель Apple прямо на Mac. Если ты сам включил в настройках имена от Claude и ввёл свой ключ Anthropic, а модели Apple нет или она не ответила, в Anthropic (Claude) отправляются уменьшенная копия скриншота, названия приложения и окна и распознанный на скриншоте текст — только чтобы придумать имя. Без этой настройки или без ключа ничего не отправляется.",
                "<b>Shotlark для Windows.</b> Имя файла по содержимому снимка составляется прямо на компьютере. Если ты сам включил в настройках «Спрашивать имя у Claude» и ввёл свой ключ Anthropic, в Anthropic (Claude) отправляются уменьшенная копия снимка (JPEG до 1024 пикселей), названия приложения и окна и распознанный на снимке текст — только чтобы придумать имя. Без этой настройки или без ключа ничего не отправляется.",
                "<b>Cliplark</b> кроме описанного выше в интернет ничего не отправляет."]),
            ("Расширения для браузера", [
                "В расширениях на этом сайте нет отчётов об ошибках и аналитики. Настройки хранятся средствами самого Chrome; у Subtitle Tools и Steady Speed, если в Chrome включена синхронизация, он сам переносит их между твоими устройствами через аккаунт Google.",
                "<b>Subtitle Tools.</b> Субтитры берёт у самого сайта с видео (YouTube или kino.watch). Перевод нейросетью Claude выключен по умолчанию. Если ты сам его включил и ввёл свой ключ Anthropic, текст субтитров и название видео уходят в Anthropic (Claude) с твоим ключом и по его правилам. Ключ и готовые переводы хранятся только в этом браузере. Встроенный переводчик Chrome — часть самого браузера и работает по правилам Chrome.",
                "<b>Steady Speed</b> и <b>Clear Site Data</b> в интернет ничего не отправляют."]),
            ("Этот сайт", [
                "Без аналитики, рекламы и cookies; шрифты загружаются с самого сайта. Сайт размещён на GitHub Pages — GitHub, как любой хостинг, видит технические данные запросов, например IP-адрес."]),
            ("Сроки и удаление", [
                "<b>На твоём компьютере</b> данные лежат, пока ты их не удалишь. Как удалить программу вместе с ними и что останется, написано на странице каждой программы.",
                "<b>На моём сервере</b> (api.kvp-projects.com) хранятся только те, чей ключ выдан или куплен через него. Продажи Pro пока нет: сейчас это ключи, которые я выдаю сам, например для vpn-app. Хранятся почта, на которую выдан ключ, номер лицензии, планы и до какого дня они оплачены, счётчики расхода по месяцам; для vpn-app ещё id и имя устройства, когда оно подключалось первый и последний раз, и имя человека, если я его записал; служебный журнал этих действий. Автоматического срока нет: всё это лежит, пока я не удалю запись по твоей просьбе. В панели VPN запись заведена без имени и почты.",
                "<b>В Supabase</b> мой сервер копирует почту и список твоих прав с датами: по ним открывается синхронизация. Она работает в Dictum, Note Calc, LanguageApp, Привычках и Blockset для Android и в программах, где ты вошёл в учётную запись kvp (раздел «Android и учётная запись kvp»).",
                "<b>Копии базы.</b> Каждую ночь сервер делает копию этой базы и хранит 14 последних там же, на сервере. Копии не правятся: удалённая запись исчезает из них, когда они стираются по очереди, обычно за 14 дней.",
                "<b>Журналы сервера.</b> Журнал обращений не ведётся на адресах updates., reports., api. и sync.kvp-projects.com. Служба пишет только вид ошибки, без ключей и почты; этот журнал не больше 30 МБ, старые записи стираются сами.",
                "<b>Отчёты об ошибках</b> хранятся в Sentry по настройке Sentry: своего срока я не задавал.",
                "<b>Как удалить.</b> Хочешь, чтобы я удалил данные о тебе, {contact} Я удалю с сервера почту, планы, расход, устройства и журнал по тебе, сниму твои права в Supabase и выключу доступ в панели VPN (там останется выключенная запись без имени и почты). Выданный ключ я отзову, чтобы он перестал открывать программы; после этого на сервере не останется ничего, кроме копий из предыдущего абзаца, пока они не сотрутся."]),
            ("Вопросы", ["Если что-то непонятно или хочешь, чтобы я удалил отчёты, связанные с тобой, — {contact}."]),
        ],
        "contact": "напиши мне:",
    },
    "en": {
        "title": "Privacy",
        "lead": "In short: my apps work on your computer and don’t collect anything about you. Below is everything they send over the internet, and why.",
        "sections": [
            ("Your data stays on your computer", [
                "Notes, clipboard history, screenshots and screen recordings, dictations, texts and settings are kept only on your computer. I can’t see them and don’t upload them anywhere."]),
            ("Error reports — if you want", [
                "When something breaks, an app can send a report so I can find and fix the bug. Reports are sent only with your consent: the app asks on first launch, and you can turn them off in its settings at any time.",
                "On a Mac, a report contains the app and macOS versions, details about the Mac (processor, memory, free space) and technical notes about what happened before the error. It never includes your texts, dictations, files, screenshots or keys; the path to your home folder is replaced with “~”.",
                "Reports go through my server reports.kvp-projects.com to Sentry (data stored in the EU). My server doesn’t pass your IP address on, and Sentry is set not to store IP addresses."]),
            ("Updates and licenses", [
                "Once a day an app checks for a new version and reads the license policy file on updates.kvp-projects.com. It’s a plain file download: nothing about you or how you use the app is sent. Like any website, the server sees the address the request came from. A new version is installed only with your consent, and automatic checks can be turned off in settings. The app files themselves come from there too — my own server, which keeps no access log.",
                "A license key contains the email it was issued to and is checked right on your computer, without contacting a server. In an activation link the key comes after the “#” sign — browsers never send that part of the address to a server.",
                "The Windows versions work the same way: your data stays on the computer, error reports go only with your consent (they carry the Windows version and computer details, never captures, texts or file names), and updates are checked and downloaded from the same server. The app verifies each update’s signature itself before installing it."]),
            ("Android and your kvp account", [
                "Dictum and Note Calc for Android keep your data on the phone. They check for and download updates from updates.kvp-projects.com and verify the file’s signature themselves before installing. Note Calc sends error reports only with your consent, as on the computer; Dictum for Android sends none.",
                "<b>A kvp account is optional.</b> You can sign in with a code from an email or with Google. The email with the code is sent by Resend (EU). Signing in with Google passes on your email and name; they’re kept in the account. The account is for sync and for your subscription key to arrive by itself.",
                "<b>Sync.</b> Once you’re signed in, what syncs is kept in your account in Supabase (servers in Frankfurt) and only you can reach it: for Note Calc your notes (no images or files), for Dictum scenarios, processings, the dictionary, History and recordings without sound, plus each device’s name and app version, for Cliplark the clipboard history and lists. To delete the account with this data, write to me.",
                "<b>Cliplark</b> encrypts the history and lists on your devices with a key that never goes to the server: Supabase holds only ciphertext, and all it can see is each record’s size and the time it changed. A new device gets the key from one of yours — by a QR code or a code to type in. So that the phone learns of a new copy at once, my server sends it an empty signal with no content through Firebase Cloud Messaging (Google); for that the account keeps the phone’s address for signals, erased when you sign out. <b>Cliplark for Android</b> keeps the history on the phone and doesn’t read the clipboard in the background: a copy enters the history when you open the app, tap the “Сохранить буфер” (Save clipboard) tile or use “Share”. Only if you turn on “Сохранять копии сами” (Save copies by themselves) yourself (the version from the site only), the app uses Accessibility to notice just a tap on “Copy” and the system’s “Copied” note — it keeps nothing else on screen and sends it nowhere. The app sends no error reports and checks for and downloads updates from updates.kvp-projects.com.",
                "<b>Dictum for Android</b> recognizes speech with the phone’s own means, without sending sound. If you choose cloud recognition or AI processing with your own key yourself, the recording or text goes to that service, as on the Mac.",
                "<b>LanguageApp for Android</b> keeps recordings, phrases, the dictionary, books and conversations on the phone; speech is recognized by the phone itself, and translation without AI is done by Google’s translator on the phone (it downloads language models from Google once). Breaking down recordings, translation while reading, “Words on a topic”, practice phrases and reading texts written by AI (the chosen topic, genre, length and grammar are sent, and for a topic of yours up to 8 of its words from your dictionary; as many go into a conversation too), the translator and the conversation use AI in one of two ways, chosen in “Ещё → Настройки → Нейросеть” (More → Settings → AI). <b>Your own key:</b> the text goes to the service you chose (for example OpenAI, Anthropic or Google Gemini) with your key and under its terms, and in a conversation your voice goes to Google Gemini. <b>The kvp service</b> (with a subscription): text goes through my server api.kvp-projects.com to an AI I chose (currently Google Gemini, and Cerebras for punctuation in cloud recognition), voice in a conversation goes to Google Gemini with a short-lived key from my server, and cloud recognition of recordings and speech goes to Soniox; the AI key is kept only on the server, which counts only requests and minutes and doesn’t store the texts — except the breakdown of catalog book pieces: it is shared by all readers of that book and kept with nothing linking it to you. If you’re signed in with a subscription, recordings, phrases, the dictionary, books, topics and conversations are kept in your account (Supabase, Frankfurt), up to 1 GB; the sound of recordings isn’t sent there. The catalog in Reading fetches lists and texts from open libraries by itself: stories from global-asp.github.io (Global Storybooks), books through a search on my server api.kvp-projects.com (a copy of Project Gutenberg’s open catalog; requests aren’t logged), or through gutendex.com if it doesn’t answer, and book files and covers from gutenberg.org or its mirror gutenberg.pglaf.org; only the language and the search words go there, nothing about you, and the words of catalog books are translated by the phone, without AI; a ready shared breakdown of a catalog book is fetched from api.kvp-projects.com, sending only a fingerprint (hash) of the book’s piece, the book’s number in the catalog and your native language, to show how much of the book is prepared. For a YouTube video (by link or “Share”) the phone itself asks youtube.com, sending only the video’s id and getting back its title, its still from i.ytimg.com and its subtitles; the video itself isn’t downloaded, and my server takes no part. “Listen to the text” reads with the phone’s own voice on the phone; a “live” voice is made by Google Gemini: with your own key the sentences’ text goes there directly, with a subscription through my server api.kvp-projects.com (it counts only characters and doesn’t store the text); the finished sound is kept on the phone. An “Audio file” (a voice message, a podcast) is recognized whole with a subscription: the compressed sound goes through my server api.kvp-projects.com to Soniox, the text comes back, and the file and its text are deleted at Soniox right away; nothing is kept on the server. Without a subscription the phone recognizes the file itself. “Share” as a file sends a book, topic or words the way you choose (mail, a messenger) — without my server. To friends inside the app (you need to be signed in, no subscription) a parcel goes through your account in Supabase (Frankfurt) and is kept there until your friend takes it, no longer than 30 days; your friend sees your email and you see theirs, and the app asks every 15 minutes whether new parcels have come. The app sends no error reports and checks for and downloads updates from updates.kvp-projects.com.",
                "<b>Habits (Привычки) for Android</b> keeps habits, marks and the words for tasks on the phone. Reminders, the screen lock and its tasks work on the phone itself, without the network. If you choose a calendar in settings, habits are written to the phone’s calendars, and Google Calendar itself syncs them with Google; the app only reads your calendars’ events to show them beside your habits and sends them nowhere. If you’re signed in, habits, marks and words are kept in your account (Supabase, Frankfurt). <b>Family:</b> if you connected a parent with a code from your phone, they see your habits and marks and can add habits for you; either of you can end the link. The app sends no error reports and checks for and downloads updates from updates.kvp-projects.com.",
                "<b>Blockset</b> keeps your layout — modes, pages, blocks — on the phone. It takes the counts on icons from notifications only if you give it access: it counts them per app, doesn’t read their text and sends nothing anywhere. Search finds contacts and settings on the phone itself; a web query opens the browser with the search engine you chose. Launch and search history stays on the phone. Once you’re signed in, modes, pages and settings are kept in your kvp account (Supabase, Frankfurt); widgets and history don’t go there. The app sends no error reports and checks for and downloads updates from updates.kvp-projects.com.",
                "<b>Волейбол (Volleyball)</b> works only with a kvp account. Groups, players, game days, matches and scores are kept in Supabase (servers in Frankfurt) and everyone in your group sees them; your email isn’t shown to them. The version from the site checks for and downloads updates from updates.kvp-projects.com, like the other apps; the Google Play version is updated by Play. It sends no error reports. <b>To delete your account</b>, do it right in the app: “Аккаунт” (Account) → “Удалить аккаунт” (Delete account) — your kvp account and your group memberships are deleted at once; or write to me. The players and matches stay with the group."]),
            ("What individual apps send", [
                "<b>Dictum.</b> By default speech is recognized right on your Mac; the models are downloaded once from Hugging Face. If you choose cloud recognition (OpenAI, Groq, Deepgram, ElevenLabs) or AI text processing (Anthropic, OpenAI, Groq), the recording or text goes to the service you chose, with your own key and under its terms. Ollama, LM Studio and Apple’s model run on your Mac. Apple’s built-in recognition works under Apple’s terms.",
                "<b>Textum.</b> AI actions send the selected text and the command to Anthropic (Claude) with your own key — or process it with Apple’s model right on your Mac. Currency conversion downloads exchange rates from open.er-api.com, without any of your data.",
                "<b>Note Calc.</b> Downloads exchange rates for currencies from open.er-api.com, without any of your data.",
                "<b>Shotlark for Mac.</b> A file name from the screenshot’s content is made by Apple’s model right on your Mac. Only if you turned on names from Claude in Settings and entered your own Anthropic key, and Apple’s model is missing or gave no answer, a small copy of the screenshot, the app and window names and the text recognized on it go to Anthropic (Claude) — just to name the file. Without that setting or a key nothing is sent.",
                "<b>Shotlark for Windows.</b> A file name from the capture’s content is made right on your computer. Only if you turned on “Ask Claude for the name” in Settings and entered your own Anthropic key, a small copy of the capture (a JPEG of up to 1024 pixels), the app and window names and the text recognized on it go to Anthropic (Claude) — just to name the file. Without that setting or a key nothing is sent.",
                "<b>Cliplark</b> sends nothing beyond what is described above."]),
            ("Browser extensions", [
                "The extensions on this site have no error reports and no analytics. Settings are kept by Chrome itself; for Subtitle Tools and Steady Speed, if sync is on in Chrome, Chrome carries them between your devices through your Google account.",
                "<b>Subtitle Tools.</b> Subtitles come from the video site itself (YouTube or kino.watch). Translation with Claude is off by default. Only if you turned it on and entered your own Anthropic key, the subtitle text and the video title go to Anthropic (Claude), with your key and under its terms. The key and finished translations are kept only in this browser. Chrome’s built-in translator is part of the browser and works under Chrome’s terms.",
                "<b>Steady Speed</b> and <b>Clear Site Data</b> send nothing over the internet."]),
            ("This website", [
                "No analytics, ads or cookies; fonts are served by the site itself. The site is hosted on GitHub Pages — like any host, GitHub sees technical request data such as the IP address."]),
            ("How long data is kept, and deleting it", [
                "<b>On your computer</b> data stays until you delete it. How to remove an app along with it, and what stays, is on each app’s page.",
                "<b>On my server</b> (api.kvp-projects.com) only people whose key was issued or bought through it are stored. Pro isn’t on sale yet: for now these are keys I issue myself, for vpn-app for example. Stored: the email the key is issued to, the license number, plans and the day they’re paid through, usage counters by month; for vpn-app also a device’s id and name, when it first and last connected, and a person’s name if I noted it; a service log of these actions. There’s no automatic deadline: it all stays until I delete the record at your request. The VPN panel’s record has no name or email.",
                "<b>In Supabase</b> my server keeps a copy of your email and your rights with their dates: sync opens by them. It works in Dictum, Note Calc, LanguageApp, Habits and Blockset for Android and wherever you signed in to a kvp account (see “Android and your kvp account”).",
                "<b>Copies of the database.</b> Every night the server copies this database and keeps the last 14, on the same server. Copies aren’t edited: a deleted record leaves them as they’re erased in turn, normally within 14 days.",
                "<b>Server logs.</b> No access log is kept at updates., reports., api. and sync.kvp-projects.com. The service writes only the kind of an error, without keys or emails; this log is at most 30 MB, and old entries are erased by themselves.",
                "<b>Error reports</b> are kept in Sentry according to Sentry’s settings: I haven’t set a period of my own.",
                "<b>How to delete.</b> If you’d like me to delete data about you, {contact} I’ll delete your email, plans, usage, devices and log entries from the server, take away your rights in Supabase and switch off your access in the VPN panel (a switched-off record without a name or email stays there). I’ll revoke the issued key so that it stops opening the apps; after that nothing stays on the server except the copies from the paragraph above, until they’re erased."]),
            ("Questions", ["If something is unclear, or you’d like me to delete reports related to you, {contact}."]),
        ],
        "contact": "write to me:",
    },
}

e = html.escape


def rel(p):
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(ROOT, p))


def parse_changelog(path):
    """Keep a Changelog, the shelf's rules: [{version|None, date, sections: [{title, items}]}], newest first."""
    if not path or not os.path.exists(rel(path)):
        return None
    out, cur, sec = [], None, None
    for raw in open(rel(path), encoding="utf-8").read().splitlines():
        line = raw.strip()
        if line.startswith("## "):
            head = line[3:].replace("[", "").replace("]", "")
            first = head.split(" ")[0]
            date = re.search(r"\d{4}-\d{2}-\d{2}", head)
            cur = {"version": first if re.fullmatch(r"\d+(\.\d+)*", first) else None, "date": date.group(0) if date else None, "sections": []}
            out.append(cur)
            sec = None
        elif line.startswith("### ") and cur is not None:
            sec = {"title": line[4:].strip(), "items": []}
            cur["sections"].append(sec)
        elif line.startswith(("- ", "* ")) and cur is not None:
            if sec is None:
                sec = {"title": "", "items": []}
                cur["sections"].append(sec)
            sec["items"].append(line[2:].strip())
        elif line and raw.startswith("  ") and sec and sec["items"]:
            sec["items"][-1] += " " + line
    return [r for r in out if any(s["items"] for s in r["sections"])]


def inline(s):
    s = e(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", s)


@functools.lru_cache(maxsize=None)
def feed_now(feed):
    """The versions in the app's update feed: ../updates/<feed>/appcast.xml (or note-calc's latest.json, one version)
    as committed in the updates repo (HEAD), not the working tree — release.sh writes feeds there before publish.sh
    uploads the files, and the site must never link to a download that isn't on the update server yet."""
    updates = os.path.join(ROOT, "..", "updates")
    def committed(name):
        r = subprocess.run(["git", "-C", updates, "show", f"HEAD:{feed}/{name}"], capture_output=True)
        return r.stdout if r.returncode == 0 else None
    tauri = committed("latest.json")   # note-calc: Tauri's updater feed
    if tauri is not None:
        v = json.loads(tauri).get("version")
        return [v] if v else []
    xml = committed("appcast.xml")
    if xml is None:
        return []
    items = ET.fromstring(xml).findall("./channel/item")
    return [v for v in (i.findtext(SPARKLE + "shortVersionString") for i in items) if v]


def latest_mac(feed):
    """The newest PUBLISHED version of the feed. None before the first release."""
    return max(feed_now(feed), key=lambda v: [int(x) for x in v.split(".")], default=None)


def withdrawn(version, now):
    """Pulled from the feed (pull-release.sh), going by the versions in it now: gone from it while an older one is
    still there, or nothing is left. A version older than all of `now` is only history: Note Calc's latest.json holds
    one version, and a feed may drop its oldest items."""
    return version not in now and (not now or any(num(v) < num(version) for v in now))


@functools.lru_cache(maxsize=None)
def feed_history(feed):
    """Every version that ever appeared in the app's COMMITTED feed (the updates repo's git history, not the working
    tree): {version: when it first appeared — that commit's time, UTC}. One `git log -p` per feed; only that makes a
    version published (release.sh may write a feed that publish.sh never commits)."""
    updates = os.path.join(ROOT, "..", "updates")
    for name, pattern in (("latest.json", r'"version"\s*:\s*"([^"]+)"'),          # note-calc: Tauri's updater feed
                          ("appcast.xml", r"<sparkle:shortVersionString>([^<]+)<")):
        r = subprocess.run(["git", "-C", updates, "log", "--reverse", "-p", "--format=\x01%ct", "--", f"{feed}/{name}"],
                           capture_output=True, text=True)
        out, when = {}, None
        for line in (r.stdout if r.returncode == 0 else "").splitlines():
            if line.startswith("\x01"):
                when = datetime.datetime.fromtimestamp(int(line[1:]), datetime.timezone.utc)
            elif line.startswith("+") and not line.startswith("+++"):
                for v in re.findall(pattern, line):
                    out.setdefault(v.strip(), when)
        if out:
            return out
    return {}


def num(v):
    return [int(x) for x in v.split(".")]


MONTHS = {"ru": ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"),
          "en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")}


def day(iso, lang, short=False):
    """2026-10-11 → «11 октября 2026» / «11 окт» (short), "October 11, 2026" / "Oct 11"."""
    if not iso:
        return ""
    y, m, d = (int(x) for x in iso.split("-"))
    month = MONTHS[lang][m - 1]
    if lang == "ru":
        return f"{d} {month[:3] if short and month != 'мая' else month}" + ("" if short else f" {y}")
    return f"{month[:3]} {d}" if short else f"{month} {d}, {y}"


def mac_platform(p):
    return next((pl for pl in p.get("platforms", []) if pl["kind"] == "mac"), None)


def platform_log(p, kind):
    """The product's Windows or Android journal as a product of its own for releases(): same page and icon, its own feed and anchors. None without that platform."""
    pl = next((pl for pl in p.get("platforms", []) if pl["kind"] == kind), None)
    if not pl:
        return None
    return {"id": p["id"], "_key": f'{p["id"]}-{kind}', "_kind": kind, "_anchor": {"windows": "vw", "android": "va"}[kind],
            "name": f'{p["name"]} ({PLATFORM[kind]})', "changelog": pl["changelog"], "changelog_en": pl.get("changelog_en"),
            "headlines": {}, "platforms": [{"kind": "mac", "feed": pl["feed"]}]}


def windows_log(p):
    return platform_log(p, "windows")


def other_logs(p):
    """Journals of the product's platforms besides the Mac, in the order of the page."""
    return [q for q in (platform_log(p, "windows"), platform_log(p, "android")) if q]


def fold(release, older):
    """`release` with the items of `older` (versions never published, newest first) added: same section title — appended
    to it, a new title — a new section at the end. People got all of it at once, with this version."""
    secs = [{"title": s["title"], "items": list(s["items"])} for s in release["sections"]]
    for o in older:
        for s in o["sections"]:
            same = next((x for x in secs if x["title"] == s["title"]), None)
            if same:
                same["items"] += s["items"]
            else:
                secs.append({"title": s["title"], "items": list(s["items"])})
    return {**release, "sections": secs}


_releases = {}


def releases(p, lang):
    """The product's released versions, newest first, and whether they are the Russian log on an English page (no
    changelog_en: shown in Russian, marked so — the same on the product page, /updates/ and the feed).
    A Mac app: a version counts only if it ever appeared in its committed feed history (feed_history) — the site never
    runs ahead of «Download». A version that never did (cut, but not given to people) isn't shown on its own: its items
    fold into the next published version, and so do the items of a version pulled from the feed (withdrawn); versions
    after the newest published one wait. Each release of a Mac app gets `published` — when it first appeared in the feed (the RSS pubDate)."""
    key = (p.get("_key", p["id"]), lang)
    if key in _releases:
        return _releases[key]
    log = parse_changelog(p.get("changelog_en")) if lang == "en" else None
    ru_only = lang == "en" and log is None
    if log is None:
        log = parse_changelog(p.get("changelog"))
    released = [r for r in (log or []) if r["version"]]
    mac = mac_platform(p)
    if mac:
        history, now, out, pending = feed_history(mac["feed"]), feed_now(mac["feed"]), [], []
        for r in reversed(released):                      # oldest first
            if r["version"] in history and not withdrawn(r["version"], now):
                out.append({**fold(r, pending[::-1]), "published": history[r["version"]]})
                pending = []
            else:
                pending.append(r)
        released = out[::-1]
    _releases[key] = (released, ru_only)
    return _releases[key]


def items(r):
    return [i for s in r["sections"] for i in s["items"]]


def headline(p, r, lang, ru_only):
    """One line of news for a release: the changelog's first item (CHANGELOG-RULES: the most notable comes first), or,
    for versions released before that rule, `headlines` in content.json ({"0.4.0": {"ru": …, "en": …}}).
    Returns (text, ru_only of that text)."""
    h = (p.get("headlines") or {}).get(r["version"])
    if h:
        return (h.get(lang) or h["ru"]), (lang == "en" and not h.get("en"))
    return items(r)[0], ru_only


def feed(data, lang):
    """Every published release of every Mac app, newest first: [(product, release, ru_only)]. Same day — content.json
    order, then the newer version first."""
    out = []
    for idx, p in enumerate(data):
        for q in (p, *other_logs(p)):
            if q and mac_platform(q):
                rs, ru_only = releases(q, lang)
                out += [(idx, q, r, ru_only) for r in rs]
    out.sort(key=lambda x: (x[2]["date"] or "", -x[0], num(x[2]["version"])), reverse=True)
    return [(p, r, ru) for _, p, r, ru in out]


def ru_attr(ru_only):
    return ' lang="ru"' if ru_only else ""


def make_icon(p):
    icon = p["icon"]
    dest = os.path.join(OUT, "assets", "icons", p["id"] + ".png")
    src = next((rel(icon[k]) for k in ("icns", "fallback", "png") if icon.get(k) and os.path.exists(rel(icon[k]))), None)
    if not src:
        sys.exit(f"❌ нет значка для {p['id']}")
    subprocess.run(["sips", "-s", "format", "png", "--resampleHeightWidthMax", "288", src, "--out", dest],
                   check=True, capture_output=True)
    return "assets/icons/" + os.path.basename(dest)


def beta(p, lang):
    """The «Бета» mark: every product until content.json says "beta": false (a 1.0 release)."""
    return f' <span class="beta">{T[lang]["beta"]}</span>' if p.get("beta", True) else ""


def beta_note(p, lang):
    return f'<p class="meta beta-note">{T[lang]["betaNote"]}</p>' if p.get("beta", True) else ""


def ink(shape, cls):
    """A pencil shape from the sprite (assets/ink.svg), stretched over its box, in the text colour."""
    return f'<svg class="{cls}" aria-hidden="true"><use href="/assets/ink.svg#{shape}"></use></svg>'


def page(lang, title, description, body, path, image=None, noindex=False, current=None):
    """One page; links are from the site root (the site lives at the domain root). `path`: "" or "dictum/".
    `image`: a path from the site root for og:image (the app icon). `noindex`: no canonical / hreflang, kept out of
    search (the activation page, 404). `current`: "updates" marks that nav link as the current page."""
    other = "en" if lang == "ru" else "ru"
    switch = f"/en/{path}" if lang == "ru" else f"/{path}"
    home = "/en/" if lang == "en" else "/"
    url = f"https://{DOMAIN}/{'en/' if lang == 'en' else ''}{path}"
    if noindex:
        seo = '<meta name="robots" content="noindex">'
    else:
        seo = (f'<link rel="canonical" href="{url}">\n'
               f'<link rel="alternate" hreflang="ru" href="https://{DOMAIN}/{path}">\n'
               f'<link rel="alternate" hreflang="en" href="https://{DOMAIN}/en/{path}">\n'
               f'<link rel="alternate" hreflang="x-default" href="https://{DOMAIN}/{path}">\n'
               f'<meta property="og:type" content="website">\n<meta property="og:url" content="{url}">\n'
               f'<meta property="og:title" content="{e(title)}">\n<meta property="og:description" content="{e(description)}">\n'
               f'<meta property="og:locale" content="{"ru_RU" if lang == "ru" else "en_US"}">'
               + (f'\n<meta property="og:image" content="https://{DOMAIN}/{image}">' if image else ""))
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
{seo}
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="preload" href="/assets/fonts/geist-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/style.css">
<link rel="alternate" type="application/rss+xml" title="{e(T[lang]['rssTitle'])}" href="{home}updates.xml">
<script src="/assets/site.js" defer></script>
</head>
<body>
<div class="wrap">
<header class="top"><a class="brand" href="{home}">kvp projects</a><nav class="nav"><a href="{home}updates/"{' aria-current="page"' if current == "updates" else ""}>{T[lang]['updates']}</a><a class="lang" href="{switch}" hreflang="{other}">{T[lang]['langSwitch']}</a></nav></header>
<main>
{body}
</main>
<footer class="foot"><span>© 2026 {T[lang]['author']}</span><span class="foot-links"><span><a href="{home}updates/">{T[lang]['updates']}</a> · <a href="{home}updates.xml">{T[lang]['rss']}</a></span><a href="{home}privacy/">{T[lang]['privacy']}</a><a class="mail" href="#" data-u="kvp5359" data-d="gmail.com">{T[lang]['contact']}</a></span></footer>
<script>/* The address is put together on click: not in the page for spam bots. */
document.querySelectorAll('a.mail').forEach(a => a.addEventListener('click', e => {{ e.preventDefault(); location.href = 'mailto:' + a.dataset.u + '@' + a.dataset.d; }}));</script>
</div>
</body>
</html>
"""


def actions(p, lang):
    t, out = T[lang], []
    # Dictum and Textum speak only Russian: an English page says so next to the download.
    ui = f' · {t["uiRuOnly"]}' if lang == "en" and "en" not in p.get("ui_langs", ["en", "ru"]) else ""
    for pl in p["platforms"]:
        if pl["kind"] == "mac":
            arch = f' · {pl["arch"]}' if pl.get("arch") else ""   # e.g. "Apple silicon" for arm64-only builds
            v = latest_mac(pl["feed"])
            if v:
                url = f"{RELEASES}/{pl['feed']}-{v}/{urllib.parse.quote(pl['file'])}-{v}.dmg"
                out.append(f'<a class="button" href="{url}">{ink("btn", "frame")}<span>{t["download"]}</span></a>'
                           f'<span class="meta">{t["version"].format(v=v)} · {t["requires"].format(min=pl["min"])}{arch}{ui}</span>')
            else:
                out.append(f'<span class="button is-off">{t["soon"]}</span><span class="meta">{t["requires"].format(min=pl["min"])}{arch}{ui}</span>')
        elif pl["kind"] == "windows":
            # Only a public platform has a button: preview has a feed, but isn't advertised (core/spec/rules/NEW-PLATFORM.md).
            v = latest_mac(pl["feed"]) if pl.get("status") == "public" else None
            if v:
                url = f"{RELEASES}/{pl['feed']}-{v}/{urllib.parse.quote(pl['file'])}-{v}-setup.exe"
                out.append(f'<a class="button" href="{url}">{ink("btn", "frame")}<span>{t["downloadWindows"]}</span></a>'
                           f'<span class="meta">{t["version"].format(v=v)} · {t["requires"].format(min=pl["min"])} · {pl["arch"]}{ui} · {t["windowsUnsigned"]}</span>')
            else:
                out.append(f'<span class="button is-off">{PLATFORM[pl["kind"]]} — {t["soon"]}</span>')
        elif pl["kind"] == "android":
            v = latest_mac(pl["feed"]) if pl.get("status") == "public" else None
            if v:
                url = f"{RELEASES}/{pl['feed']}-{v}/{urllib.parse.quote(pl['file'])}-{v}.apk"
                out.append(f'<a class="button" href="{url}">{ink("btn", "frame")}<span>{t["downloadAndroid"]}</span></a>'
                           f'<span class="meta">{t["version"].format(v=v)} · {t["requires"].format(min=pl["min"])}{ui}</span>')
            else:
                out.append(f'<span class="button is-off">{PLATFORM[pl["kind"]]} — {t["soon"]}</span>')
        elif pl["kind"] == "chrome":
            if pl.get("store"):
                out.append(f'<a class="button is-wide" href="{e(pl["store"])}">{ink("btn", "frame")}<span>{t["store"]}</span></a>')
            else:
                out.append(f'<span class="button is-off">{t["chromeSoon"]}</span>')
        else:
            out.append(f'<span class="button is-off">{PLATFORM[pl["kind"]]} — {t["soon"]}</span>')
    return "".join(f'<div class="action">{a}</div>' for a in out)


def mail_address(lang):
    """The support address as text, for whoever has no mail program to open: assets/site.js puts it together (not in the page for spam bots), a click still opens mail."""
    return f'<a class="mail" href="#" data-show data-u="kvp5359" data-d="gmail.com">kvp5359 {MAIL_AT[lang]} gmail.com</a>'


def update_link(lang):
    return f'<a href="/{"en/" if lang == "en" else ""}update/">{T[lang]["manualUpdate"]}</a>'


def windows_help(p, lang):
    """What a Windows page has to say besides the button: the SmartScreen window, the license, uninstalling, what to do when something breaks."""
    pl = next((pl for pl in p["platforms"] if pl["kind"] == "windows"), None)
    if not pl:
        return ""
    h = WINDOWS_HELP[lang]
    return (f'<section class="uninstall"><h2>{e(h["title"].format(name=p["name"]))}</h2>'
            f'<p>{e(h["warning"].format(file=pl["file"]))}</p>'
            f'<p>{e(h["license"].format(path=pl["license_path"][lang]))}</p>'
            f'<p>{e(h["remove"].format(name=p["name"], keeps=pl["keeps"][lang]))}</p>'
            f'<p>{e(h["problem"].format(log=pl["log"], mail="{mail}")).replace("{mail}", mail_address(lang))}</p>'
            f'<p>{e(h["update"].format(link="{link}")).replace("{link}", update_link(lang))}</p></section>')


def android_help(p, lang):
    """What an Android page has to say besides the button: installing a file from the site, updates, removing, what to do when something breaks."""
    pl = next((pl for pl in p["platforms"] if pl["kind"] == "android"), None)
    if not pl:
        return ""
    h = ANDROID_HELP[lang]
    return (f'<section class="uninstall"><h2>{e(h["title"].format(name=p["name"]))}</h2>'
            f'<p>{e(h["install"].format(file=pl["file"]))}</p><p>{e(h["updates"])}</p>'
            f'<p>{e(h["remove"].format(name=p["name"]))}</p>'
            f'<p>{e(h["problem"].format(mail="{mail}")).replace("{mail}", mail_address(lang))}</p></section>')


def platform_changes(p, lang):
    return "".join(changes(q, lang) for q in other_logs(p))


def changes(p, lang):
    """«What's new» (id="changes"): the newest release open, older ones folded; each release has id="v<version>" — the
    feed and /updates/ link there (assets/site.js unfolds an older one)."""
    t = T[lang]
    released, ru_only = releases(p, lang)
    if not released:
        return ""

    def block(r):
        secs = "".join(f'<h4>{e(s["title"])}</h4><ul>{"".join(f"<li>{inline(i)}</li>" for i in s["items"])}</ul>'
                       for s in r["sections"] if s["items"])
        return (f'<section class="release" id="{p.get("_anchor", "v")}{e(r["version"])}"{ru_attr(ru_only)}><h3>{t["version"].format(v=r["version"])}'
                f'<span class="meta"> · {day(r["date"], lang)}</span></h3>{secs}</section>')

    first, rest = released[0], released[1:]
    note = f'<p class="meta">{t["noEn"]}</p>' if ru_only else ""
    older = f'<details><summary>{t["older"]}</summary>{"".join(block(r) for r in rest)}</details>' if rest else ""
    more = (f'<p class="app-updates"><a href="/{"en/" if lang == "en" else ""}updates/#{p["id"]}">{t["appUpdates"].format(name=e(p["name"]))}</a></p>'
            if mac_platform(p) and "_key" not in p else "")
    if "_key" in p:
        help = {"windows": WINDOWS_HELP, "android": ANDROID_HELP}[p["_kind"]][lang]
        return f'<section class="changes" id="changes-{p["_kind"]}"><h2>{help["changes"]}</h2>{note}{block(first)}{older}</section>'
    title = t["changesMac"] if other_logs(p) else t["changes"]   # a page with another platform too: say which one this is
    return f'<section class="changes" id="changes"><h2>{title}</h2>{ink("under", "under")}{note}{block(first)}{older}{more}</section>'


def news(p, lang):
    """The «New in x.y.z» plate under a Mac app's header: the published version's first item, links to #changes."""
    if not mac_platform(p):
        return ""
    released, ru_only = releases(p, lang)
    if not released:
        return ""
    r = released[0]
    return (f'<a class="news" href="#changes"><span class="pulse" aria-hidden="true"></span>'
            f'<b>{T[lang]["newInMac" if other_logs(p) else "newIn"].format(v=e(r["version"]))}</b><span class="news-text"{ru_attr(headline(p, r, lang, ru_only)[1])}>{inline(headline(p, r, lang, ru_only)[0])}</span>'
            f'<span class="news-date">{day(r["date"], lang, short=True)} →</span></a>')


def fresh_badge(p, lang):
    """«Обновлено · x.y.z» next to the name on a product's card: the newest published release of any of its platforms; hidden,
    assets/site.js shows it while it is at most 14 days old (the site is rebuilt only on publish, so the date is checked in the browser). No JS — no badge."""
    newest, label = None, ""
    for q in (p, *other_logs(p)):
        if mac_platform(q):
            released, _ = releases(q, lang)
            if released and released[0]["date"] and (newest is None or released[0]["date"] > newest["date"]):
                # Another platform's version isn't the Mac's: «Android 0.1.4» next to a Mac at 0.7.0, not a bare «0.1.4».
                newest, label = released[0], (f'{PLATFORM[q["_kind"]]} ' if "_kind" in q else "")
    if not newest:
        return ""
    return f' <span class="fresh" data-released="{newest["date"]}" hidden>{T[lang]["updated"].format(v=e(label + newest["version"]))}</span>'


def platform_marks(p, lang):
    """Small grey marks of the platforms the product can be had on, in the card's corner (only what the site offers: a Windows or Android
    platform appears once it is public)."""
    kinds = [k for k in PLATFORM_ICONS if any(pl["kind"] == k for pl in p["platforms"])]
    marks = "".join(f'<svg viewBox="0 0 24 24" width="16" height="16" role="img" aria-label="{PLATFORM[k]}"><title>{PLATFORM[k]}</title>'
                    f'<path d="{PLATFORM_ICONS[k]}"/></svg>' for k in kinds)
    return f'<span class="platforms" aria-label="{T[lang]["platformsLabel"]}">{marks}</span>'


def gains(p, lang):
    """«What you get» — three gains {title, text} (content.json `gains`); none (the Chrome extensions) — no section."""
    g = p.get("gains", {}).get(lang)
    if not g:
        return ""
    cells = "".join(f'<div class="gain">{ink("dot", "gain-mark")}<b>{e(x["title"])}</b><span>{e(x["text"])}</span></div>' for x in g)
    return f'<section class="gains"><h2>{T[lang]["gains"]}</h2><div class="gains-grid">{cells}</div></section>'


CURRENCY = {"EUR": "€", "USD": "$", "GBP": "£"}


def money(amount, currency, lang):
    """3 € (ru) / €3 (en)."""
    sym = CURRENCY.get(currency, currency)
    n = f"{amount:.2f}".removesuffix(".00")   # 3 → «3», 4.9 → «4.90»
    n = n.replace(".", ",") if lang == "ru" else n
    return f"{n} {sym}" if lang == "ru" else f"{sym}{n}"


def plan_price(plan, lang):
    """«3 € в месяц · 24 € в год» from a plan's `price` ({currency, month, year}); empty without a price."""
    price = plan.get("price") or {}
    t, cur = T[lang], price.get("currency", "EUR")
    parts = [t["perMonth"].format(p=money(price["month"], cur, lang))] if "month" in price else []
    parts += [t["perYear"].format(p=money(price["year"], cur, lang))] if "year" in price else []
    return " · ".join(parts)


def sellable(plan):
    """On sale on the site: status «active» with a monthly price in numbers and a buy link (kvp doctor checks the same)."""
    price = plan.get("price")
    return (plan.get("status") == "active" and isinstance(price, dict) and isinstance(price.get("month"), (int, float))
            and str(plan.get("buyURL", "")).startswith("https://"))


def plan_name(plan, lang):
    name = plan.get("name", "")
    return name.get(lang, name.get("ru", "")) if isinstance(name, dict) else name


def pricing(p, lang):
    """«Free and Pro» on a product page — only when the product's own subscription or a bundle with it is on sale
    (status «active» in core/spec/plans.json). Lists: content.json `pro` ({free: {ru, en}, pro: {ru, en}}); prices and
    the buy links — plans.json (`price`, `buyURL`). Nothing on sale — no section (the beta pages stay as they are)."""
    own, bundles = p.get("_plans", {}).get("own"), p.get("_plans", {}).get("bundles", [])
    if not own and not bundles:
        return ""
    t, texts = T[lang], p.get("pro", {})
    lists = ""
    for key, title in (("free", t["freeList"]), ("pro", t["proList"])):
        items = texts.get(key, {}).get(lang) or []
        if items:
            lists += (f'<div class="plan-list"><h3>{title}</h3><ul>'
                      + "".join(f'<li>{ink("dot", "dot")}<span>{e(x)}</span></li>' for x in items) + '</ul></div>')
    offer = ""
    if own:
        buy = f'<a class="button" href="{e(own["buyURL"])}">{ink("btn", "frame")}<span>{t["buyPro"]}</span></a>' if own.get("buyURL") else ""
        offer += f'<div class="plan-offer"><span class="plan-price">{e(plan_price(own, lang))}</span>{buy}</div>'
    for b in bundles:
        link = f' <a href="{e(b["buyURL"])}">{e(plan_price(b, lang))}</a>' if b.get("buyURL") else f' {e(plan_price(b, lang))}'
        offer += f'<p class="meta plan-bundle">{t["inBundle"].format(name=e(plan_name(b, lang)))} —{link}</p>'
    lists = f'<div class="plan-lists">{lists}</div>' if lists else ""   # on sale before the lists are written: only the offer
    return f'<section class="pricing"><h2>{t["pricing"]}</h2>{lists}{offer}</section>'


def price_tag(p, lang):
    """On a card: «Pro from 3 € a month» when the product's own subscription is on sale."""
    own = p.get("_plans", {}).get("own")
    price = (own or {}).get("price") or {}
    if "month" not in price:
        return ""
    return f'<span class="price-tag">{T[lang]["proFrom"].format(p=money(price["month"], price.get("currency", "EUR"), lang))}</span>'


def updates_page(data, rows, icons, lang):
    """/updates/: all published releases of all Mac apps by date (`rows` — feed()), filter chips (assets/site.js; no JS — all shown)."""
    t, base = T[lang], ("en/" if lang == "en" else "")
    macs = [p for p in data if mac_platform(p) or other_logs(p)]
    chips = (f'<div class="chips" role="group" aria-label="{t["filter"]}" hidden>'
             f'<button type="button" class="chip" data-app="all" aria-pressed="true">{t["allChip"]}</button>'
             + "".join(f'<button type="button" class="chip" data-app="{p["id"]}" aria-pressed="false">{e(p["name"])}</button>' for p in macs)
             + '</div>')
    html_rows = ""
    for p, r, ru_only in rows:
        its, href = items(r), f'/{base}{p["id"]}/'
        anchor = f'{href}#{p.get("_anchor", "v")}{e(r["version"])}'
        more = f'<a class="more" href="{anchor}">{t["more"].format(n=len(its) - 3)}</a>' if len(its) > 3 else ""
        ru = f'<span class="meta"> · {t["inRu"]}</span>' if ru_only else ""
        html_rows += (f'<li class="entry" data-app="{p["id"]}"><img src="/{icons[p["id"]]}" alt="" width="48" height="48">'
                 f'<div class="entry-body"><div class="entry-head"><a class="entry-title" href="{anchor}">{e(p["name"])} {e(r["version"])}</a>'
                 f'<span class="meta">{day(r["date"], lang)}</span>{ru}</div>'
                 f'<ul{ru_attr(ru_only)}>{"".join(f"<li>{inline(i)}</li>" for i in its[:3])}</ul>{more}'
                 f'<a class="entry-link" href="{href}">{t["details"]}</a></div></li>')
    return (f'<section class="hero hero-small"><h1>{t["updates"]}</h1>{ink("under", "under")}<p class="lead">{t["updatesLead"]}</p>'
            f'<p class="subscribe"><a href="/{base}updates.xml">{t["subscribe"]}</a> · {update_link(lang)}</p></section>'
            f'{chips}<ol class="entries">{html_rows}</ol>')


def rss(rows, lang):
    """/updates.xml (ru), /en/updates.xml (en): RSS 2.0, one item per published release (`rows` — feed()), newest
    first. pubDate — when the version first appeared in its committed feed (feed_history), not the changelog date."""
    t, base = T[lang], ("en/" if lang == "en" else "")
    x = lambda v: html.escape(v, quote=False)
    date = lambda when: email.utils.format_datetime(when)
    # Newest first by that time (a version can reach the feed a day after its changelog date).
    rows = sorted(rows, key=lambda x: x[1].get("published") or datetime.datetime.min.replace(tzinfo=datetime.timezone.utc), reverse=True)
    out = []
    for p, r, ru_only in rows:
        secs = "".join((f'<p><b>{e(s["title"])}</b></p>' if s["title"] else "") + "<ul>" + "".join(f"<li>{inline(i)}</li>" for i in s["items"]) + "</ul>"
                       for s in r["sections"] if s["items"])
        if ru_only:
            secs = f'<p><i>{t["noEn"]}</i></p>' + secs
        link = f'https://{DOMAIN}/{base}{p["id"]}/#{p.get("_anchor", "v")}{r["version"]}'
        out.append(f'<item><title>{x(p["name"])} {x(r["version"])}</title><link>{x(link)}</link>'
                   f'<guid isPermaLink="false">{x(p.get("_key", p["id"]))}-{x(r["version"])}</guid>'
                   + (f'<pubDate>{date(r["published"])}</pubDate>' if r.get("published") else "")
                   + f'<description>{x(secs)}</description></item>')
    # lastBuildDate = the newest release's time in the feed, not the build time: the same file until a new release.
    newest = max((r["published"] for _, r, _ in rows if r.get("published")), default=None)
    self_url = f"https://{DOMAIN}/{base}updates.xml"
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
            f'<title>{x(t["rssTitle"])}</title><link>https://{DOMAIN}/{base}updates/</link><description>{x(t["rssDesc"])}</description>'
            f'<language>{lang}</language><atom:link href="{self_url}" rel="self" type="application/rss+xml"/>'
            + (f'<lastBuildDate>{date(newest)}</lastBuildDate>' if newest else "")
            + "\n" + "\n".join(out) + "\n</channel></rss>\n")


def command(line, lang):
    """The Terminal line for a language: content.json keeps it exactly as in UNINSTALL.md (Russian «Перетащи <App> в
    Корзину вручную» when Finder can't trash the app); an English page prints that message in English."""
    if lang == "ru":
        return line
    out, n = re.subn(r'echo "Перетащи (.+?) в Корзину вручную"', r'echo "Drag \1 to the Trash yourself"', line)
    if n != 1 or re.search("[А-Яа-яЁё]", out):
        sys.exit(f"❌ строка удаления: не нашёл текст для английской страницы: {line[:60]}…")
    return out


def uninstall(p, lang):
    """«How to uninstall»: the in-app way first (mac-app-kit Uninstaller / Note Calc's own), then the Terminal line for
    versions without it. Texts and the line — the Mac platform's `uninstall` in content.json, the line exactly as in
    core/kits/apple-kit/docs/UNINSTALL.md (Note Calc — note-calc/.claude/rules/infrastructure.md)."""
    t = T[lang]
    pl = next((pl for pl in p["platforms"] if pl["kind"] == "mac" and pl.get("uninstall")), None)
    if not pl:
        return ""
    u, name = pl["uninstall"], p["name"]
    published = latest_mac(pl["feed"])
    since = (t["uninstallSince"].format(v=published) if published and num(published) < num(u["since"])
             else t["uninstallFrom"].format(v=u["since"]))
    settings = u.get("settings", {}).get(lang) or t["uninstallSettings"]
    keeps = f' {e(u["keeps"][lang])}' if u.get("keeps") else ""
    note = f' {e(u["manual_note"][lang])}' if u.get("manual_note") else ""
    return (f'<section class="uninstall"><h2>{t["uninstallMac" if other_logs(p) else "uninstall"]}</h2>'
            f'<p>{e(t["uninstallMenu"].format(name=name, settings=settings))} {e(u["removes"][lang])}{keeps}</p>'
            f'<p>{e(t["uninstallKeep"].format(name=name, label=u.get("keep_label", {}).get(lang) or t["uninstallKeepLabel"]))}</p><p class="meta">{since}</p>'
            f'<details><summary>{t["uninstallManual"]}</summary>'
            f'<p>{e(t["uninstallManualLead"].format(name=name))}{note}</p>'
            f'<div class="cmd"><pre><code>{e(command(u["command"], lang))}</code></pre>'
            f'<button class="copy" type="button" data-done="{t["copiedCmd"]}">{t["copyCmd"]}</button></div></details></section>'
            # Copy the line; without clipboard access the line gets selected for ⌘C.
            '<script>document.querySelectorAll(".cmd .copy").forEach(b => b.addEventListener("click", () => {'
            ' const c = b.parentElement.querySelector("code"), done = () => { b.textContent = b.dataset.done; };'
            ' const select = () => { const r = document.createRange(); r.selectNodeContents(c); getSelection().removeAllRanges(); getSelection().addRange(r); };'
            ' navigator.clipboard ? navigator.clipboard.writeText(c.textContent).then(done, select) : select(); }));</script>')


def check_windows(pid, pl, rpl):
    """What a Windows page needs (core/spec/rules/NEW-PLATFORM.md): a clear stop instead of a KeyError in the middle of a build."""
    missing = [f"{k} (ru, en)" for k in ("license_path", "keeps") if not all((pl.get(k) or {}).get(lang) for lang in ("ru", "en"))]
    missing += [] if pl.get("log") else ["log"]
    if missing:
        sys.exit(f"❌ сайт: у «{pid}» для Windows в content.json нет: {', '.join(missing)} (core/spec/rules/NEW-PLATFORM.md)")
    if not rpl.get("arch"):
        sys.exit(f"❌ сайт: у «{pid}» для Windows в реестре нет arch")
    if rpl.get("minOS") not in WINDOWS_NAMES:
        sys.exit(f"❌ сайт: у «{pid}» для Windows минимальная система {rpl.get('minOS')}: добавь её название в WINDOWS_NAMES в build.py")


def merge_registry(data):
    """Identity fields come from the kvp registry (core/spec/products.json): per site platform the feed, file name,
    link scheme, minimum macOS and «Apple silicon» for arm64-only builds; per product the changelogs (in the platform
    folder) and the icon (in the product's brand/). content.json keeps only what is written for people."""
    sys.path.insert(0, os.path.join(ROOT, "..", "release", "shared"))
    import registry
    reg = registry.load()
    # Subscriptions on sale (status «active»); KVP_PLANS — another plans.json, to preview the blocks before a launch.
    plans_path = os.environ.get("KVP_PLANS") or os.path.join(ROOT, "..", "spec", "plans.json")
    plans = {k: v for k, v in json.load(open(plans_path, encoding="utf-8"))["plans"].items() if sellable(v)}
    for p in data:
        if p["id"] not in reg:
            sys.exit(f"❌ сайт: продукта «{p['id']}» из content.json нет в реестре core/spec/products.json")
        rp = reg[p["id"]]
        root = registry.product_root(p["id"], rp)
        hidden = []
        for pl in p["platforms"]:
            found = next(((n, x) for n, x in rp["platforms"].items() if x.get("site") == pl["kind"]), None)
            if found is None:
                sys.exit(f"❌ сайт: у «{p['id']}» в content.json есть платформа «{pl['kind']}», а в реестре — нет "
                         "(поле site у платформы в core/spec/products.json)")
            name, rpl = found
            # A Windows or Android platform isn't on the site until it is public: no «soon» and no mark (KVP_SITE_SHOW_WINDOWS: to preview them, never in a real build).
            if pl["kind"] in ("windows", "android") and rpl.get("status") != "public" and not os.environ.get("KVP_SITE_SHOW_WINDOWS"):
                hidden.append(pl)
                continue
            for key in ("feed", "file", "scheme", "status"):
                if rpl.get(key):
                    pl[key] = rpl[key]
            if pl["kind"] == "windows":
                check_windows(p["id"], pl, rpl)
                pl["min"] = WINDOWS_NAMES[rpl["minOS"]]   # from the registry: a new minimum must get its name here
                pl["status"] = "public"   # here only public ones, or KVP_SITE_SHOW_WINDOWS
                pl["arch"] = ", ".join(rpl["arch"])
                folder = os.path.join(root, rpl["dir"])
                pl["changelog"] = os.path.join(folder, "CHANGELOG.md")
                if os.path.exists(os.path.join(folder, "CHANGELOG.en.md")):
                    pl["changelog_en"] = os.path.join(folder, "CHANGELOG.en.md")
                continue
            if pl["kind"] == "android":
                if rpl.get("minOS") not in ANDROID_NAMES:
                    sys.exit(f"❌ сайт: у «{p['id']}» для Android минимальная система {rpl.get('minOS')}: добавь её название в ANDROID_NAMES в build.py")
                pl["min"] = ANDROID_NAMES[rpl["minOS"]]
                pl["status"] = "public"
                folder = os.path.join(root, rpl["dir"])
                pl["changelog"] = os.path.join(folder, "CHANGELOG.md")
                if os.path.exists(os.path.join(folder, "CHANGELOG.en.md")):
                    pl["changelog_en"] = os.path.join(folder, "CHANGELOG.en.md")
                continue
            elif rpl.get("minOS"):
                pl["min"] = f"macOS {rpl['minOS']}"
            if rpl.get("arch") == ["arm64"]:
                pl["arch"] = "Apple silicon"
            folder = os.path.join(root, rpl["dir"])
            if "changelog" not in p:
                p["changelog"] = os.path.join(folder, "CHANGELOG.md")
                if os.path.exists(os.path.join(folder, "CHANGELOG.en.md")):
                    p["changelog_en"] = os.path.join(folder, "CHANGELOG.en.md")
        p["platforms"] = [pl for pl in p["platforms"] if not any(pl is h for h in hidden)]
        p["_plans"] = {"own": plans.get(f'{p["id"]}-pro'),
                       "bundles": [b for b in plans.values() if b.get("kind") == "bundle" and p["id"] in b.get("apps", [])]}
        if rp.get("icon"):
            icon = p.setdefault("icon", {})
            icon["fallback" if "icns" in icon else "png"] = os.path.join(root, rp["icon"])
    return data


def build():
    data = merge_registry(json.load(open(os.path.join(ROOT, "content.json"), encoding="utf-8"))["products"])
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, "assets", "icons"))
    for name in ("style.css", "favicon.svg", "activate.js", "site.js"):
        shutil.copy(os.path.join(ROOT, "assets", name), os.path.join(OUT, "assets"))
    shutil.copytree(os.path.join(ROOT, "assets", "fonts"), os.path.join(OUT, "assets", "fonts"))
    open(os.path.join(OUT, "assets", "ink.svg"), "w").write(pencil.sprite())
    icons = {p["id"]: make_icon(p) for p in data}
    kinds = [k for k in PLATFORM if any(pl["kind"] == k for p in data for pl in p["platforms"])]
    later = [k for k in ("windows", "android", "ios") if k not in kinds]
    # Two lists, not by platform: apps (each card shows its platforms) and browser extensions; content.json order within each.
    is_ext = lambda p: all(pl["kind"] == "chrome" for pl in p["platforms"])
    groups = [("apps", [p for p in data if not is_ext(p)]), ("extensions", [p for p in data if is_ext(p)])]

    for lang in ("ru", "en"):
        t = T[lang]
        base = "en/" if lang == "en" else ""
        sections, n = "", 0
        for gid, products in groups:
            cards = ""
            for p in products:
                # The name leads; under it — what the app gives you (`benefit`), not what it is; in the corner — where it runs.
                cards += (f'<a class="card" href="/{base}{p["id"]}/">{ink("card1" if n % 2 == 0 else "card2", "frame")}'
                          f'<img src="/{icons[p["id"]]}" alt="" width="72" height="72">'
                          f'<span class="card-text"><span class="card-head"><b>{e(p["name"])}</b>{beta(p, lang)}{fresh_badge(p, lang)}</span>'
                          f'<span class="benefit">{e(p["benefit"][lang])}</span>{price_tag(p, lang)}</span>{platform_marks(p, lang)}</a>')
                n += 1
            if cards:
                sections += (f'<section class="group" id="{gid}"><div class="group-head"><h2>{t["groups"][gid]}</h2></div>'
                             f'<div class="grid">{cards}</div></section>')
        nxt = f'<p class="meta next">{t["next"].format(list=", ".join(PLATFORM[k] for k in later))}</p>' if later else ""
        # «Latest updates»: the newest published release of each Mac app, the three most recent (one line per app — a
        # busy app doesn't push the others out).
        rows, seen, latest = feed(data, lang), set(), []
        for x in rows:
            if x[0].get("_key", x[0]["id"]) not in seen:   # Mac and Windows are separate lines, or one would hide the other
                seen.add(x[0].get("_key", x[0]["id"]))
                latest.append(x)
        fresh = "".join(f'<li><a class="feed-row" href="/{base}{p["id"]}/#{p.get("_anchor", "v")}{e(r["version"])}"><img src="/{icons[p["id"]]}" alt="" width="32" height="32">'
                        f'<b>{e(p["name"])} {e(r["version"])}</b><span class="feed-text"{ru_attr(headline(p, r, lang, ru)[1])}>{inline(headline(p, r, lang, ru)[0])}</span>'
                        f'<span class="feed-date">{day(r["date"], lang, short=True)}</span></a></li>' for p, r, ru in latest[:3])
        fresh = (f'<section class="fresh-box" aria-labelledby="fresh"><div class="fresh-head"><h2 id="fresh">{t["fresh"]}</h2>'
                 f'<a href="/{base}updates/">{t["allUpdates"]}</a></div><ul>{fresh}</ul></section>') if fresh else ""
        body = f'<section class="hero"><h1>{t["h1"]}</h1>{ink("under", "under")}<p class="lead">{t["lead"]}</p></section>{fresh}{sections}{nxt}'
        write(base + "index.html", page(lang, t["title"], t["lead"], body, ""))
        write(base + "updates/index.html", page(lang, f'{t["updates"]} — kvp projects', t["updatesLead"], updates_page(data, rows, icons, lang),
                                                "updates/", current="updates"))
        write(base + "updates.xml", rss(rows, lang))

        for p in data:
            feats = "".join(f'<li>{ink("dot", "dot")}<span>{e(f)}</span></li>' for f in p["features"][lang])
            body = (f'<a class="back" href="/{base}">← {t["all"]}</a>'
                    f'<section class="product"><img src="/{icons[p["id"]]}" alt="" width="144" height="144">'
                    f'<div class="product-head"><h1>{e(p["name"])}{beta(p, lang)}</h1><p class="lead benefit-lead">{e(p["benefit"][lang])}</p></div></section>'
                    f'{news(p, lang)}<p class="summary">{e(p["summary"][lang])}</p><div class="actions">{actions(p, lang)}</div>'
                    f'{beta_note(p, lang)}{gains(p, lang)}{pricing(p, lang)}'
                    f'<section class="features"><h2>{t["features"]}</h2><ul>{feats}</ul></section>{changes(p, lang)}{uninstall(p, lang)}{platform_changes(p, lang)}{windows_help(p, lang)}{android_help(p, lang)}')
            write(f'{base}{p["id"]}/index.html', page(lang, f'{p["name"]} — {p["tagline"][lang]}', p["summary"][lang], body, p["id"] + "/", image=icons[p["id"]]))

    # The license activation page: the purchase email links here (license-tool issue prints the link); the key is in
    # the fragment (#key=…), which browsers never send to the server. assets/activate.js does the rest.
    for lang in ("ru", "en"):
        t = T[lang]
        base = "en/" if lang == "en" else ""
        apps = []
        for p in data:   # one line per product, whatever the platforms: the Mac's, or the only one with a link scheme
            pl = min((pl for pl in p["platforms"] if pl.get("scheme")), key=lambda pl: pl["kind"] == "windows", default=None)
            if pl:
                apps.append({"id": p["id"], "name": p["name"], "scheme": pl["scheme"], "page": f"/{base}{p['id']}/",
                             "path": pl.get("license_path", {}).get(lang, "")})
        texts = {k: t[k] for k in ("openIn", "noKey", "copied", "copyManually", "unknownApp", "paste")}
        texts["download"] = t["downloadApp"]
        payload = json.dumps({"apps": apps, "texts": texts}, ensure_ascii=False).replace("</", "<\\/")
        body = (f'<section class="hero"><h1>{t["activateTitle"]}</h1>{ink("under", "under")}<p class="lead">{t["activateLead"]}</p></section>'
                f'<div class="actions" id="open"></div><p class="key-line"><code id="key"></code></p>'
                f'<div class="action"><button class="button" id="copy" type="button">{ink("btn", "frame")}<span>{t["copy"]}</span></button></div>'
                f'<script type="application/json" id="activate-data">{payload}</script><script src="/assets/activate.js"></script>')
        write(f"{base}activate/index.html", page(lang, t["activateTitle"], t["activateLead"], body, "activate/", noindex=True))

    # The privacy page: what leaves the Mac and why (PRIVACY above), linked from every footer.
    for lang in ("ru", "en"):
        pv, base = PRIVACY[lang], ("en/" if lang == "en" else "")
        contact = f'{pv["contact"]} {mail_address(lang)}'
        secs = "".join(f'<h2>{e(h)}</h2>' + "".join(f'<p>{x.replace("{contact}", contact)}</p>' for x in paras)
                       for h, paras in pv["sections"])
        body = (f'<section class="hero"><h1>{pv["title"]}</h1>{ink("under", "under")}<p class="lead">{pv["lead"]}</p></section>'
                f'<section class="prose">{secs}</section>')
        write(f"{base}privacy/index.html", page(lang, f'{pv["title"]} — kvp projects', pv["lead"], body, "privacy/"))

    for lang in ("ru", "en"):
        write(f'{"en/" if lang == "en" else ""}update/index.html', update_page(data, lang))

    write("404.html", page("ru", T["ru"]["notFound"], "", f'<section class="hero"><h1>{T["ru"]["notFound"]}</h1>'
                           f'<p class="lead"><a href="/">{T["ru"]["home"]}</a> · <a href="/en/">Home</a></p></section>', "", noindex=True))
    # Search engines: every indexable page in both languages (not /activate/ and 404 — they are noindex).
    paths = [""] + [p["id"] + "/" for p in data] + ["updates/", "update/", "privacy/"]
    urls = "".join(f"<url><loc>https://{DOMAIN}/{pre}{path}</loc></url>\n" for path in paths for pre in ("", "en/"))
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n')
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: https://{DOMAIN}/sitemap.xml\n")
    write("CNAME", DOMAIN + "\n")
    write(".nojekyll", "")
    print(f"✅ {DOMAIN}: {len(data)} продуктов → docs/")


def update_page(data, lang):
    """/update/: installing the new version over the old one by hand, for when an app doesn't update by itself."""
    h, base = UPDATE_HELP[lang], ("en/" if lang == "en" else "")
    # Only apps with a button on their page right now.
    def downloadable(p):
        return any(pl["kind"] == "mac" and latest_mac(pl["feed"]) or pl["kind"] in ("windows", "android") and pl.get("status") == "public" and latest_mac(pl["feed"])
                   for pl in p["platforms"])
    apps = ", ".join(f'<a href="/{base}{p["id"]}/">{e(p["name"])}</a>' for p in data if downloadable(p))
    steps = lambda items: "<ol>" + "".join(f"<li>{e(i)}</li>" for i in items) + "</ol>"
    body = (f'<section class="hero hero-small"><h1>{h["title"]}</h1>{ink("under", "under")}<p class="lead">{h["lead"]}</p></section><section class="prose">'
            f'<h2>{h["where"][0]}</h2>' + "".join(f'<p>{x.replace("{apps}", apps)}</p>' for x in h["where"][1])
            + f'<h2>{h["mac"][0]}</h2>{steps(h["mac"][1])}<p>{h["mac"][2]}</p>'
            f'<h2>{h["windows"][0]}</h2>{steps(h["windows"][1])}<p>{h["windows"][2]}</p>'
            f'<h2>{h["android"][0]}</h2>{steps(h["android"][1])}<p>{h["android"][2]}</p>'
            f'<h2>{h["chrome"][0]}</h2><p>{h["chrome"][1][0]}</p>'
            f'<h2>{h["help"][0]}</h2><p>{h["help"][1][0].replace("{mail}", mail_address(lang))}</p></section>')
    return page(lang, f'{h["title"]} — kvp projects', h["lead"], body, "update/")


def write(path, text):
    full = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, "w", encoding="utf-8").write(text)


if __name__ == "__main__":
    build()
