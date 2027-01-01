#!/usr/bin/env python3
"""Збирання вебчастини застосунку LEX_K для iPhone (тека ios/).

Код береться з того самого src/ (app.js, shell.html), що й для Telegram і артефакту.
Відмінності для iPhone — лише тут і в ios/web-src/:
    ios/web-src/ios-head.html  — шапка сторінки (без Telegram SDK і Google Fonts, шрифти з пакета)
    ios/web-src/ios.js         — місток до застосунку: сповіщення, «Поділитися», посилання, оновлення даних
    PATCHES нижче              — точкові заміни в src/app.js (усе, що стосується Telegram-бота)

Кожна заміна має спрацювати рівно один раз. Якщо src/app.js змінили так, що заміна
не знаходить свого місця, скрипт зупиняється з назвою заміни: виправте її тут.
src/, index.html і bot.json цей скрипт не змінює.

Запуск (з кореня репозиторію):
    python3 tools/build_ios.py            зібрати ios/LEXK/web/ і ios/LEXKWidget/widget.json
    python3 tools/build_ios.py --check    лише перевірити, що всі заміни знаходять своє місце
"""
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ROOT, SRC, read, with_extras  # noqa: E402

IOS = ROOT / "ios"
WEB_SRC = IOS / "web-src"
OUT = IOS / "LEXK" / "web"
WIDGET = IOS / "LEXKWidget" / "widget.json"
DATA_MARK, APP_MARK = "<!--LEXK:DATA-->", "<!--LEXK:APP-->"
# супровідні файли, які застосунок підвантажує сам (fetch); ті самі, що йдуть в артефакт
FILES = ["kpk.json", "kk.json", "poshuk.json", "poshuk-vaks.json", "poshuk-beb.json", "poshuk-dbr.json",
         "poshuk-npu.json", "kks-index.txt", "kks-cites.txt"]

# (назва, що шукати — регулярний вираз, на що замінити)
PATCHES = [
    ("рядок сповіщень бота (tgRow)",
     r"const tgRow = \(param,title,sub\) => '<button class=\"row\" data-a=\"tglink\"[^\n]*\n",
     "const tgRow = () => '';\n"),
    ("блок «Сповіщення в Telegram» у «Стежу»",
     r"   '<div class=\"sh\">Сповіщення в Telegram</div>[^\n]*\n   '<p class=\"note\">Бот @lexa_praktyka_bot[^\n]*</p>'\+\n",
     "   iosNotifBlock()+\n"),
    ("підказка про сповіщення в порожньому переліку підписок",
     r"; сповіщення про її зміну — кнопкою «Сповіщення в Telegram» на картці\.",
     "; про позначку відступу чи зміни застосунок повідомить, якщо ввімкнути сповіщення нижче."),
    ("згадка бота в «Перевірці посилань»",
     r" Те саме вміє бот: надішліть йому фрагмент або /check\.",
     ""),
    ("позначка «Макет» на екрані вибору органу",
     r"(<h1>З чим ви працюєте\?</h1>)<span class=\"demo\">Макет</span>",
     r"\1"),
    ("«Надіслати в чат» → системне «Поділитися»",
     r"  else if\(a===\"sharesend\"\)\{",
     "  else if(a===\"sharesend\"&&window.LEXK_IOS){ window.LEXK_IOS.share(shareLink(),(S.title||\"LEX_K\").trim()); }\n  else if(a===\"sharesend\"){"),
    ("підпис кнопки «Надіслати в чат»",
     r">Надіслати в чат<",
     ">Надіслати<"),
]


def patched_app() -> str:
    app = read(SRC / "app.js")
    for name, pat, rep in PATCHES:
        app, n = re.subn(pat, rep, app)
        if n != 1:
            raise SystemExit(f"tools/build_ios.py: заміна «{name}» спрацювала {n} раз(ів) замість одного — "
                             f"src/app.js змінився, виправте PATCHES")
    ios_js = read(WEB_SRC / "ios.js")
    for s, what in ((app, "src/app.js"), (ios_js, "ios/web-src/ios.js")):
        if "</script" in s:
            raise SystemExit(f"{what}: у коді не може бути рядка </script")
    return app.rstrip("\n") + "\n\n" + ios_js


def shell() -> str:
    s = read(SRC / "shell.html")
    s, n = re.subn(r"<link[^>]+fonts\.g(?:oogleapis|static)\.com[^>]*>", "", s)
    if n < 1:
        raise SystemExit("src/shell.html: не знайшов підключення Google Fonts — перевірте шрифти для iPhone")
    for mark in (DATA_MARK, APP_MARK):
        if s.count(mark) != 1:
            raise SystemExit(f"src/shell.html: позначка {mark} має бути рівно один раз")
    return s


def widget_items(d: dict) -> list:
    """Позиції для віджета «Позиція ВС»: лише з короткою тезою бази, від найновіших."""
    out = []
    for p in d["p"]:
        h, dd = (p.get("h") or "").strip(), (p.get("d") or [[]])[0]
        if not h or len(h) > 230 or len(dd) < 3 or not dd[1] or p.get("src"):
            continue
        out.append({"i": p["i"], "h": h, "c": "ВП ВС" if p.get("c") == "ВП" else "ККС ВС", "d": dd[1], "n": dd[2] or ""})
    out.sort(key=lambda x: x["d"], reverse=True)
    return out[:150]


def commit() -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def main() -> int:
    app, sh = patched_app(), shell()
    if "--check" in sys.argv:
        print("tools/build_ios.py: усі заміни для iPhone знаходять своє місце в src/app.js")
        return 0
    data = with_extras(read(ROOT / "data.json"))
    if "</script" in data:
        raise SystemExit("data.json: у даних не може бути рядка </script")
    d = json.loads(data)
    page = read(WEB_SRC / "ios-head.html").rstrip("\n") + "\n" + sh.replace(APP_MARK, app).rstrip("\n") + "\n</body></html>\n"
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "fonts").mkdir(parents=True)
    (OUT / "index.tpl.html").write_text(page, encoding="utf-8")
    (OUT / "data.json").write_text(data, encoding="utf-8")
    for f in FILES:
        shutil.copyfile(ROOT / f, OUT / f)
    for f in sorted((WEB_SRC / "fonts").glob("*.woff2")):
        shutil.copyfile(f, OUT / "fonts" / f.name)
    built = datetime.now(timezone.utc).replace(microsecond=0)
    (OUT / "build.json").write_text(json.dumps({"built": built.isoformat().replace("+00:00", "Z"), "epoch": int(built.timestamp()),
                                                "commit": commit(), "cut": d.get("e", ""), "positions": len(d["p"])}), encoding="utf-8")
    items = widget_items(d)
    if len(items) < 10:
        raise SystemExit("для віджета знайшлося менше 10 позицій з короткою тезою")
    WIDGET.write_text(json.dumps({"cut": d.get("e", ""), "p": items}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    size = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file())
    print(f"ios/LEXK/web: {size // 1024} КБ · позицій: {len(d['p'])} · для віджета: {len(items)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
