# LEX_K для iPhone

Застосунок для App Store. Екрани й логіка — ті самі `src/app.js` і `src/shell.html`, що показують Telegram і артефакт; окремої копії коду тут немає. Оболонка (Swift) додає те, що в Telegram робить бот або сам Telegram.

## Що де

| Шлях | Що це |
| --- | --- |
| `../tools/build_ios.py` | збирає вебчастину в `LEXK/web/` і `LEXKWidget/widget.json` (обидва не в git). Точкові заміни в `src/app.js` для iPhone — у переліку `PATCHES`; якщо заміна не знаходить свого місця, скрипт зупиняється з її назвою |
| `web-src/ios.js` | місток вебчастини до оболонки: сповіщення, «Поділитися», буфер обміну, блок «Джерела» і «Приватність» у «Про дані» |
| `web-src/ios-head.html` | шапка сторінки: шрифти з пакета, без Telegram SDK і Google Fonts |
| `LEXK/` | оболонка: `WebContainer` (сторінка з пакета за схемою `lexk-app://`), `DataUpdater` (оновлення бази), `Notifier` (місцеві сповіщення), `Spotlight` (позиції в пошуку iPhone) |
| `LEXKWidget/` | віджет «Позиція ВС дня» (малий, середній, великий, екран блокування) |
| `project.yml` | опис проєкту для XcodeGen; `LEXK.xcodeproj` створюється командою `xcodegen generate` |
| `../privacy.html` | політика приватності (адреса на GitHub Pages вказана в `project.yml`) |
| `../.github/workflows/ios.yml` | збирання на macOS у GitHub, запуск у симуляторі зі знімками екранів, надсилання в TestFlight |

## Чим застосунок відрізняється від версії в Telegram

- Працює без мережі: код і база лежать у пакеті застосунку.
- База оновлюється без нової версії в App Store: застосунок бере з сайту проєкту лише дані (`index.html` → блок даних, `kpk.json`, `kk.json`, `poshuk*.json`, `kks-*.txt`). Код лишається тим, що пройшов перевірку Apple. Якщо з новими даними застосунок не запускається, він повертається до даних із пакета.
- Сповіщення місцеві, без бота: застосунок порівнює стару й нову базу на iPhone. Бачить лише позначки бази ВС («з відступом», «змінена») і нові позиції.
- «Поділитися» відкриває системне меню; посилання те саме, що в Telegram (`t.me/lexa_praktyka_bot/praktyka?startapp=…`).
- Посилання на екрани: `lexk://open/pos-15734`, `lexk://open/s-<код>`, `lexk://open/check`, `lexk://open/search`.
- Оплати, реєстрації, реклами й аналітики немає.

## Зібрати

```bash
python3 tools/build_ios.py          # з кореня репозиторію
cd ios && xcodegen generate         # brew install xcodegen
open LEXK.xcodeproj                 # Xcode 26 або новіший
```

Без Mac з Xcode: кожен коміт у гілку `claude/**`, що зачіпає `ios/`, збирається в GitHub (Actions → LEX_K iOS); знімки екранів із симулятора — в артефакті `lexk-ios`.

Після зміни `src/app.js` у main запустіть `python3 tools/build_ios.py --check`: він скаже, чи всі заміни для iPhone ще на місці.

## TestFlight і App Store

Потрібен обліковий запис Apple Developer Program. Потім у GitHub → Settings → Secrets and variables → Actions додати:

| Секрет | Звідки |
| --- | --- |
| `APPLE_TEAM_ID` | developer.apple.com → Membership details → Team ID |
| `ASC_KEY_ID`, `ASC_ISSUER_ID` | App Store Connect → Users and Access → Integrations → App Store Connect API → ключ із роллю Admin |
| `ASC_KEY_P8` | вміст завантаженого файла `AuthKey_….p8` |

Далі: створити застосунок в App Store Connect з Bundle ID `app.lexk.praktyka`, у GitHub → Actions → LEX_K iOS → Run workflow позначити «Надіслати збірку в TestFlight». Цей крок написано за документацією Apple, але не перевірено: без облікового запису розробника його не запустити.

Тексти для сторінки в App Store і відповіді для перевірки Apple — у теці проєкту `lexk/appstore/`.
