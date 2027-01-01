#!/usr/bin/env python3
"""Збирання застосунку LEX_K з репозиторію — єдиного джерела коду.

Код застосунку живе лише тут:
    src/app.js           — скрипт застосунку (усі екрани, логіка, версія для комп'ютера)
    src/shell.html       — розмітка й стилі; місця для даних і скрипту позначено
                           <!--LEXK:DATA--> та <!--LEXK:APP-->
    src/pages-head.html  — шапка сторінки для GitHub Pages (Telegram Web App SDK)
Дані — окремо:
    data.json            — усе, що вбудовується в <script id="data"> (дає конвеєр бази знань)
    data/referrals.json  — передачі кримінальних справ на ОП ККС / ВП ВС; ведеться в репозиторії,
                           при збиранні додається до даних як поле ref
    data/positions.json  — позиції, яких немає в data.json: пропущені конвеєром позиції бази ВС (lpd: true)
                           і висновки з оглядів ККС (поле src); ведеться в репозиторії, додається до p
    data/povnota.json    — карти «Повнота доказування»; ведеться в репозиторії, додається як поле pov

Команди (запускати з кореня репозиторію):
    python3 tools/build.py
        зібрати index.html (GitHub Pages / Telegram), dist/lexk-artifact.html
        (для публікації артефакту LEX_K) і bot.json (дані бота).

    python3 tools/build.py --data-from ЗІБРАНИЙ.html
        узяти з будь-якої зібраної копії застосунку (наприклад, після build_lexa.py
        у базі знань) ЛИШЕ дані, а код лишити з src/. Якщо код у тій копії
        відрізняється від src/, скрипт пише різницю в dist/code-diff.txt і
        зупиняється: перенесіть потрібні зміни коду в src/ і запустіть ще раз
        (або додайте --force, щоб свідомо відкинути код тієї копії).

    python3 tools/build.py --check
        перевірити, що index.html у репозиторії зібрано з поточних src/ і data.json
        (код виходу 1, якщо ні).
"""
import argparse
import difflib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
DIST = ROOT / "dist"
DATA_RE = re.compile(r'<script id="data" type="application/json">(.*?)</script>', re.S)


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


ART_RE = re.compile(r"[Сс]т\.\s*(\d+(?:-\d+)?)")
CODE_RE = re.compile(r"\b(КК|КПК|ЦК)\b|Закону|Конституції")


def ref_articles(issue: str, extra: list) -> list:
    """Статті питання у вигляді «96-1 КК»: з тексту (ст. N ... КК/КПК у межах 40 знаків) і з поля art."""
    out = []
    for m in ART_RE.finditer(issue):
        c = CODE_RE.search(issue, m.end(), m.end() + 40)
        if c and c.group(1):
            out.append(m.group(1) + " " + c.group(1))
    out += [re.sub(r"^ст\.\s*", "", a) for a in extra]
    return sorted(set(out))


def add_positions(d: dict) -> None:
    """data/positions.json → p. lpd: true — позиції бази ВС, яких не взяв конвеєр (пропускаються, коли номер є в data.json);
    решта — висновки з оглядів ККС (поле src; пропускаються, коли їхнє рішення, id ЄДРСР, уже є в базі)."""
    f = ROOT / "data" / "positions.json"
    if not f.exists():
        return
    x = json.loads(read(f))
    have = {r[3] for p in d["p"] for r in (p.get("d") or []) if len(r) > 3 and r[3]}
    ids = {p["i"] for p in d["p"]}
    topics = {t["s"]: t for t in d.get("t") or []}
    for it in x["items"]:
        if it["i"] in ids:
            continue
        p = {k: v for k, v in it.items() if k not in ("sec", "lpd")}
        if not it.get("lpd"):
            # висновок з огляду ККС: пропускаємо, якщо його рішення вже є в базі
            if any(r[3] in have for r in it["d"]):
                continue
            p["src"] = x["src"] + (f", розділ {it['sec']}" if it.get("sec") else "")
        d["p"].append(p)
        for s in p.get("o") or []:
            if s in topics:
                topics[s]["n"] = topics[s].get("n", 0) + 1


def fix_dates(d: dict) -> None:
    """У базі ВС дата постанови часом на день раніша за справжню: беремо дату з реєстру (kks-index.txt) за id ЄДРСР."""
    real = {}
    for line in read(ROOT / "kks-index.txt").splitlines():
        if line and not line.startswith("#"):
            _, day, ident, _ = line.split("|")
            real[ident] = f"{day[:4]}-{day[4:6]}-{day[6:]}"
    for p in d["p"]:
        for r in p.get("d") or []:
            if len(r) > 3 and r[1] and r[3] in real:
                r[1] = real[r[3]]


def with_extras(data: str) -> str:
    """Додає до даних те, що ведеться в репозиторії: передачі на ОП/ВП (data/referrals.json → ref),
    позиції з оглядів ККС (data/positions.json → p) і карти повноти доказування (data/povnota.json → pov)."""
    d = json.loads(data)
    add_positions(d)
    fix_dates(d)
    ref = ROOT / "data" / "referrals.json"
    if ref.exists():
        r = json.loads(read(ref))
        items = []
        for it in r["items"]:
            it = dict(it)
            it["a"] = ref_articles(it.get("issue", ""), it.pop("art", []))
            items.append(it)
        d["ref"], d["refUpdated"] = items, r.get("updated", "")
    pov = ROOT / "data" / "povnota.json"
    if pov.exists():
        d["pov"] = {k: v for k, v in json.loads(read(pov)).items() if k != "_"}
    return json.dumps(d, ensure_ascii=False, separators=(",", ":"))


def assemble(data: str) -> tuple[str, str]:
    """Повертає (index.html для Pages, фрагмент для артефакту)."""
    data = with_extras(data)
    shell, app = read(SRC / "shell.html"), read(SRC / "app.js")
    for mark in ("<!--LEXK:DATA-->", "<!--LEXK:APP-->"):
        if shell.count(mark) != 1:
            raise SystemExit(f"src/shell.html: позначка {mark} має бути рівно один раз")
    if "</script" in app:
        raise SystemExit("src/app.js: у коді не може бути рядка </script")
    body = shell.replace("<!--LEXK:DATA-->", data).replace("<!--LEXK:APP-->", app)
    pages = read(SRC / "pages-head.html").rstrip("\n") + "\n" + body.rstrip("\n") + "\n</body></html>\n"
    return pages, body


def split_html(html: str) -> tuple[str, str, str]:
    """Розкладає зібрану копію на (дані, код скрипту, розмітку без даних і скрипту)."""
    m = DATA_RE.search(html)
    if not m:
        raise SystemExit("у файлі немає блоку <script id=\"data\">")
    data = m.group(1)
    rest = html[m.end():]
    s0, s1 = rest.find("<script>"), rest.rfind("</script>")
    app = rest[s0 + len("<script>"):s1] if s0 >= 0 and s1 > s0 else ""
    # розмітка — від <title> (без обгортки публікації артефакту) до блоку даних
    pre = html[:m.start()]
    t = pre.find("<title>")
    return data, app, pre[t:] if t >= 0 else pre


def check_data(data: str) -> dict:
    try:
        d = json.loads(data)
    except json.JSONDecodeError as e:
        raise SystemExit(f"дані не є коректним JSON: {e}")
    if not isinstance(d, dict) or "p" not in d:
        raise SystemExit("у даних немає позицій (ключ \"p\") — це не дані LEX_K")
    return d


def write_outputs(data: str) -> None:
    d = check_data(data)
    pages, body = assemble(data)
    (ROOT / "index.html").write_text(pages, encoding="utf-8")
    DIST.mkdir(exist_ok=True)
    (DIST / "lexk-artifact.html").write_text(body, encoding="utf-8")
    sys.path.insert(0, str(ROOT / "bot"))
    from export_bot_json import export, export_more  # noqa: E402
    bot = export(ROOT / "index.html", ROOT / "bot.json")
    more = export_more(ROOT)
    sys.path.insert(0, str(ROOT / "tools"))
    from cards import update as update_cards  # noqa: E402
    cards_note = update_cards(bot)
    print(f"index.html: {len(pages) // 1024} КБ · dist/lexk-artifact.html · {bot.name}: {bot.stat().st_size // 1024} КБ · {more.name}: {more.stat().st_size // 1024} КБ · позицій: {len(d['p'])}")
    print(cards_note)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-from", metavar="HTML", help="узяти дані з цієї зібраної копії, код лишити з src/")
    ap.add_argument("--force", action="store_true", help="з --data-from: відкинути код тієї копії, навіть якщо він відрізняється")
    ap.add_argument("--check", action="store_true", help="перевірити, що index.html зібрано з src/ і data.json")
    a = ap.parse_args()

    if a.check:
        pages, _ = assemble(read(ROOT / "data.json"))
        ok = read(ROOT / "index.html") == pages
        print("index.html зібрано з src/ і data.json" if ok else "index.html НЕ відповідає src/ і data.json: запустіть python3 tools/build.py")
        sys.path.insert(0, str(ROOT / "bot"))
        from export_bot_json import more_text  # noqa: E402
        have = {p["i"] for p in json.loads(read(ROOT / "bot.json"))["p"]}
        more_ok = (ROOT / "bot-more.json").exists() and read(ROOT / "bot-more.json") == more_text(ROOT, have)
        if not more_ok:
            print("bot-more.json НЕ відповідає kpk.json і kk.json: запустіть python3 tools/build.py")
        return 0 if ok and more_ok else 1

    if a.data_from:
        html = read(Path(a.data_from))
        data, app, markup = split_html(html)
        check_data(data)
        cur_app = read(SRC / "app.js")
        cur_markup = read(SRC / "shell.html").split('<script id="data"')[0]
        diffs = []
        if app.strip() != cur_app.strip():
            diffs += list(difflib.unified_diff(cur_app.splitlines(), app.splitlines(), "src/app.js", a.data_from + " (скрипт)", lineterm="", n=1))
        if markup.strip() != cur_markup.strip():
            diffs += list(difflib.unified_diff(cur_markup.splitlines(), markup.splitlines(), "src/shell.html", a.data_from + " (розмітка)", lineterm="", n=1))
        if diffs:
            DIST.mkdir(exist_ok=True)
            (DIST / "code-diff.txt").write_text("\n".join(diffs) + "\n", encoding="utf-8")
            only_there = sum(1 for l in diffs if l.startswith("+") and not l.startswith("+++"))
            only_repo = sum(1 for l in diffs if l.startswith("-") and not l.startswith("---"))
            print(f"Код у {a.data_from} відрізняється від src/: рядків лише там — {only_there}, лише в репозиторії — {only_repo}. Різниця: dist/code-diff.txt")
            if not a.force:
                print("Нічого не змінено. Перенесіть потрібні зміни коду в src/ і запустіть ще раз, або додайте --force, щоб узяти лише дані.")
                return 2
            print("--force: беру лише дані, код лишаю з src/.")
        (ROOT / "data.json").write_text(data, encoding="utf-8")

    write_outputs(read(ROOT / "data.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
