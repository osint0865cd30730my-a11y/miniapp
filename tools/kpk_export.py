#!/usr/bin/env python3
"""Процесуальні позиції ВС для застосунку: kpk.json з вивантаження бази правових позицій ВС.

    python3 -I tools/kpk_export.py шлях/до/RAW/LPD_export.json

Що робить:
  p — позиції з рубрик КПК, яких немає в data.json (застосунок додає їх до бази після запуску);
  g — стадії та інститути процесу, i — номер позиції → її інститути (за рубриками бази ВС);
  x — номер позиції → [висновок, дії, підстави спору] з data/dopustymist.tsv.
Наприкінці друкує нові позиції зі словом «допустим», яких ще немає в data/dopustymist.tsv:
їх треба прочитати й дописати вручну, потім запустити скрипт ще раз.
"""
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KPK = "КРИМІНАЛЬНИЙ ПРОЦЕСУАЛЬНИЙ"
# Позиції зі словом «допустим», які прочитано і які не про допустимість доказів (або без висновку про неї)
READ = {423, 452, 6701, 909, 951, 979, 3360, 3368, 4884, 5142, 5837, 6492, 7046, 7146, 12994, 15003, 10404, 11737, 851, 6655,
        14941, 14924, 13996, 15228, 13819, 14734, 14749, 14753, 14938, 15004, 9824, 10439, 10821, 11884, 14781}
# (стадія, [(ключ, назва, перша стаття, остання стаття)])
STAGES = [
    ("Початок, строки і закінчення розслідування", [
        ("erdr", "Початок розслідування, ЄРДР", 214, 215), ("pidsl", "Підслідність", 216, 216), ("obied", "Об’єднання і виділення матеріалів", 217, 218),
        ("stroky", "Строки розслідування та їх продовження", 219, 222), ("pidozra", "Повідомлення про підозру", 276, 279), ("zupyn", "Зупинення розслідування", 280, 282),
        ("zakr", "Закриття провадження, звільнення від відповідальності", 283, 289), ("vidkr", "Відкриття матеріалів (ст. 290)", 290, 290), ("akt", "Обвинувальний акт", 291, 293),
        ("prodovzh", "Продовження строку: порядок", 294, 297), ("zaochno", "Спеціальне досудове розслідування", 297.1, 297.9), ("prost", "Кримінальні проступки", 298, 302),
        ("voyen", "Воєнний стан (ст. 615)", 615, 616)]),
    ("Докази і доказування", [
        ("dopust", "Належність і допустимість доказів", 84, 90), ("dokaz", "Доказування, оцінка доказів", 91, 94), ("pokaz", "Показання", 95, 97),
        ("rechi", "Речові докази і документи", 98, 100), ("vysn", "Висновок експерта", 101, 102), ("fiks", "Протоколи, фіксування, процесуальні рішення", 103, 110)]),
    ("Слідчі (розшукові) дії", [
        ("sld", "Загальні вимоги (ст. 223)", 223, 223), ("dopyt", "Допит", 224, 227), ("vpizn", "Впізнання", 228, 232), ("obshuk", "Обшук, проникнення до житла", 233, 236),
        ("ohliad", "Огляд", 237, 239), ("ekspt", "Слідчий експеримент", 240, 240), ("osvid", "Освідування", 241, 241), ("eksp", "Призначення експертизи, зразки", 242, 245.9)]),
    ("Негласні слідчі (розшукові) дії", [
        ("nsrd", "Дозвіл, строки, фіксація, використання результатів", 246, 257), ("nspil", "Втручання у приватне спілкування", 258, 266), ("ninsh", "Контроль за вчиненням злочину та інші НСРД", 267, 275)]),
    ("Заходи забезпечення, затримання", [
        ("vyklyk", "Загальні правила, виклик, привід", 131, 158), ("dostup", "Тимчасовий доступ до речей і документів", 159, 166), ("vyluch", "Тимчасове вилучення майна", 167, 169),
        ("aresht", "Арешт майна", 170, 175), ("zapob", "Запобіжні заходи", 176, 206), ("zatrym", "Затримання особи", 207, 213)]),
    ("Оскарження під час розслідування", [("oskarzh", "Скарги слідчому судді та апеляція на його ухвали", 303, 313), ("yur", "Юрисдикція: за КПК чи в іншому суді", 0, -1)]),
    ("Засади, учасники, витрати, цивільний позов", [
        ("zakon", "Дія КПК у часі та просторі", 1, 6), ("zasady", "Засади провадження", 7, 29), ("sud", "Суд і підсудність", 30, 35.9), ("prok", "Прокурор, слідчий, оперативні підрозділи", 36, 41),
        ("zahyst", "Підозрюваний, обвинувачений, захисник", 42, 54), ("poterp", "Потерпілий", 55, 59.9), ("inshi", "Інші учасники", 60, 74), ("vidvod", "Відводи", 75, 83),
        ("povid", "Повідомлення, процесуальні строки", 111, 117), ("vytraty", "Процесуальні витрати", 118, 126), ("pozov", "Цивільний позов, відшкодування шкоди", 127, 130.9)]),
    ("Суд першої інстанції", [
        ("pidhot", "Підготовче провадження", 314, 317), ("rozgl", "Судовий розгляд", 318, 336), ("mezhi", "Межі розгляду, зміна обвинувачення", 337, 341), ("protsed", "Процедура розгляду, дослідження доказів", 342, 368),
        ("vyrok", "Вирок та інші судові рішення", 369, 380), ("sprosh", "Спрощений порядок, суд присяжних", 381, 391), ("uhody", "Угоди", 468, 476), ("pryvat", "Приватне обвинувачення", 477, 479),
        ("katehor", "Окремі категорії осіб", 480, 483), ("nepovn", "Неповнолітні", 484, 502), ("pzmh", "Примусові медичні заходи", 503, 516), ("taiemn", "Державна таємниця", 517, 523)]),
    ("Апеляція, касація, перегляд", [("apel", "Апеляція", 392, 423), ("kas", "Касація", 424, 458), ("novo", "Нововиявлені та виключні обставини", 459, 467)]),
    ("Виконання вироку, міжнародне співробітництво", [("vidnov", "Відновлення втрачених матеріалів", 524, 531), ("vykon", "Виконання судових рішень", 532, 540), ("mizhn", "Міжнародне співробітництво, видача", 541, 614)]),
]
# Рубрики без номера статті в назві: слово в шляху → інститут
FALLBACK = [("Арешт майна", "aresht"), ("Глава 9.", "pozov"), ("Глава 8.", "vytraty"), ("Глава 30.", "sprosh"), ("Глава 32.", "kas"), ("Глава 31.", "apel"), ("Глава 34.", "novo"),
            ("Глава 35.", "uhody"), ("Глава 36.", "pryvat"), ("Глава 36-1", "zakr"), ("Глава 37.", "katehor"), ("Глава 38.", "nepovn"), ("Глава 39.", "pzmh"), ("Глава 28.", "rozgl"),
            ("Глава 29.", "vyrok"), ("Глава 27.", "pidhot"), ("Глава 26.", "oskarzh"), ("Глава 24-1", "zaochno"), ("Глава 24.", "zakr"), ("Глава 21.", "nsrd"), ("Глава 20.", "sld"),
            ("Глава 18.", "zapob"), ("Глава 10.", "vyklyk"), ("Глава 5.", "fiks"), ("Глава 4.", "dopust"), ("Глава 3.", "inshi"), ("Глава 2.", "zasady"), ("Розділ IX-1", "voyen"),
            ("Розділ IX ", "mizhn"), ("Розділ VIII", "vykon"), ("Розділ VII ", "vidnov")]

# Рубрики Великої Палати мають власну структуру, без назв глав КПК
VP = [("Повідомлення про підозру", "pidozra"), ("Відкриття матеріалів", "vidkr"), ("Досудове розслідування", "stroky"), ("Докази/доказування", "rechi"), ("приватного обвинувачення", "pryvat"),
      ("Провадження в суді апеляційної інстанції", "apel"), ("Провадження в суді касаційної інстанції", "kas"), ("права > Процесуальні витрати", "vytraty"), ("Перегляд судових рішень за виключними", "novo"),
      ("Способи захисту прав у кримінальному провадженні", "aresht"), ("Спори у сфері кримінальної юрисдикції", "yur"), ("виконавчих документів у кримінальному провадженні", "yur"),
      ("завданої громадянинові незаконними діями органів", "yur")]
VP_ID = {15734: "oskarzh", 15907: "zapob"}  # рубрика загальна, інститут визначено за текстом


def num(s: str) -> float:
    a, _, b = s.partition("-")
    return int(a) + (int(b) / 10 if b else 0)


def institute(path: str):
    if path.startswith("Велика Палата"):
        return next((k for w, k in VP if w in path), None)
    leaf = path.split(" > ")[-1]
    m = re.search(r"(?:[Сс]тат\w+|ст\.)\s*(\d+(?:-\d+)?)", leaf)
    if m:
        n = num(m.group(1))
        for _, items in STAGES:
            for k, _, a, b in items:
                if a <= n < int(b) + 1 and not (k == "prodovzh" and 297 < n < 298):
                    return k
    return next((k for w, k in FALLBACK if w in path), None)


def clean(s: str) -> str:
    s = re.sub(r"<br\s*/?>|</p>", "\n", s or "")
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
    s = re.sub(r"(?<=\w)[`´](?=\w)", "’", s)
    return re.sub(r"\n\s*\n+", "\n\n", s).strip()


_INDEX = {}


def by_id(i: str) -> tuple:
    """(справа, дата) за id ЄДРСР з kks-index.txt (відкриті дані ДСА). У базі ВС для багатьох рішень немає номера справи,
    а дата в назві часом на день раніша за справжню."""
    if not _INDEX:
        for line in (ROOT / "kks-index.txt").read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#"):
                case, d, ident, _ = line.split("|")
                _INDEX[ident] = (case if re.fullmatch(r"\d+/\d+/\d+(-\w+)?", case) else "", f"{d[:4]}-{d[4:6]}-{d[6:]}")
    return _INDEX.get(i, ("", ""))


def doc(x: dict) -> list:
    """[вид, дата, справа, id ЄДРСР] — як у позицій data.json"""
    t = (x.get("title") or "").strip()
    m = re.match(r"([^,]+),\s*([\d./]+),\s*(?:№\s*)?([^;,]*)", t)
    date = ""
    if m and len(p := re.split(r"[./]", m.group(2))) == 3:
        date = f"{p[2]}-{p[1].zfill(2)}-{p[0].zfill(2)}"
    if not re.fullmatch(r"20\d\d-\d\d-\d\d", date) and x.get("adjudication_date"):
        date = (dt.datetime.fromisoformat(x["adjudication_date"].replace("Z", "+00:00")) + dt.timedelta(hours=5)).date().isoformat()
    case = m.group(3).strip() if m else ""
    kind = (m.group(1) if m else t.split(",")[0]).strip()
    known, real = by_id(str(x.get("doc_id") or ""))
    if real:
        date = real
    return [kind if re.match(r"(Постанова|Ухвала|Рішення|Вирок|Висновок)", kind) else "Рішення", date,
            case if re.search(r"\d+/\d+/\d+", case) else known, str(x.get("doc_id") or "")]


def main(src: str) -> int:
    lpd = json.loads(Path(src).read_text(encoding="utf-8"))
    have = {p["i"] for p in json.loads((ROOT / "data.json").read_text(encoding="utf-8"))["p"]}
    have |= {p["i"] for p in json.loads((ROOT / "data/positions.json").read_text(encoding="utf-8"))["items"]}
    keys = [k for _, items in STAGES for k, *_ in items]
    cat, add, idx, lost, texts = lpd["catPaths"], [], {}, [], {}
    for x in lpd["kks"] + lpd["vpCrim"]:
        paths = [cat.get(str(c["id"]), "") for c in x.get("categories") or []]
        kpk = [p for p in paths if KPK in p or p.startswith("Велика Палата") and ("кримінального процесуального права" in p or institute(p))]
        if not kpk or x["id"] in idx:
            continue
        inst = sorted({keys.index(k) for k in [*map(institute, kpk), VP_ID.get(x["id"])] if k})
        if not inst:
            lost.append((x["id"], kpk))
        idx[x["id"]] = inst
        title = re.sub(r"\s+", " ", re.sub(r"^\s*З ВІДСТУПОМ!\s*", "", clean(x["title"]))).strip()
        texts[x["id"]] = (title, clean(x["text"]))
        if x["id"] in have:
            continue
        arts = []
        for p in paths:
            code = "КПК" if "ПРОЦЕСУАЛЬН" in p.upper() else "КК" if "КРИМІНАЛЬНИЙ КОДЕКС" in p.upper() else None
            for a in re.findall(r"(?:стаття|статті)\s+(\d+(?:-\d+)?)", p):
                if code and f"ст. {a} {code}" not in arts:
                    arts.append(f"ст. {a} {code}")
        docs = [doc(d) for d in sorted((d for d in x.get("documents") or [] if d.get("title") or d.get("doc_id")), key=lambda d: "господарський суд" in (d.get("title") or ""))]
        add.append({"i": x["id"], "t": title, "x": texts[x["id"]][1][:2000], "h": "", "c": "ВП" if (x.get("tag") or {}).get("title") == "Велика Палата" else "ККС",
                    "m": x.get("mark") or "", "a": (x.get("createdAt") or "")[:10], "d": docs[:3], "k": sorted({d[2] for d in docs[3:] if d[2]}), "r": arts[:6], "o": []})
    dop = {}
    for line in (ROOT / "data/dopustymist.tsv").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            i, res, acts, why = line.split("\t")
            if int(i) in idx:
                dop[int(i)] = [res, acts.split(","), why.split(",")]
    out = {"cut": lpd["exportedAt"][:10], "n": len(idx), "g": [[t, [[k, n] for k, n, *_ in items]] for t, items in STAGES], "i": idx, "x": dop, "p": add}
    (ROOT / "kpk.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"kpk.json: процесуальних позицій {len(idx)}, додано {len(add)}, про допустимість доказів {len(dop)}, {(ROOT / 'kpk.json').stat().st_size // 1024} КБ")
    for i, p in lost:
        print(f"!! ПП {i}: рубрику не віднесено до жодного інституту: {p}")
    new = [i for i, t in texts.items() if re.search("допустим", " ".join(t), re.I) and i not in dop and i not in READ]
    if new:
        print(f"Прочитати й дописати в data/dopustymist.tsv ({len(new)}):")
        for i in new:
            print(f"  {i}\t{texts[i][0]}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
