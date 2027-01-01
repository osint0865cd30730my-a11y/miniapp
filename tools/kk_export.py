#!/usr/bin/env python3
"""Позиції ВС за Кримінальним кодексом для застосунку: kk.json з вивантаження бази правових позицій ВС.

    python3 -I tools/kpk_export.py шлях/до/RAW/LPD_export.json   # спершу процесуальні
    python3 -I tools/kk_export.py шлях/до/RAW/LPD_export.json

Що робить:
  p — позиції з рубрик КК, яких немає ні в data.json, ні в data/positions.json, ні серед доданих у kpk.json;
  g — розділи КК: [назва, частина («z» Загальна / «o» Особлива), [[ключ, назва рубрики, статті]…]];
  i — номер позиції → її рубрики (усі позиції рубрик КК, разом із тими, що вже були в застосунку);
  a — номер позиції, яка вже була в застосунку → стаття рубрики, якої бракує в її полі r.
Наприкінці друкує те, що треба дописати вручну: нові розділи (SECT) і позиції Великої Палати без рубрики (VP_ID).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kpk_export import clean, doc, num  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
# (частина, номер розділу) → коротка назва
SECT = {
    ("z", "I"): "Загальні положення", ("z", "II"): "Закон про кримінальну відповідальність", ("z", "III"): "Правопорушення, його види та стадії",
    ("z", "IV"): "Суб’єкт правопорушення", ("z", "V"): "Вина та її форми", ("z", "VI"): "Співучасть", ("z", "VII"): "Повторність, сукупність, рецидив",
    ("z", "VIII"): "Обставини, що виключають протиправність", ("z", "IX"): "Звільнення від кримінальної відповідальності", ("z", "X"): "Покарання та його види",
    ("z", "XI"): "Призначення покарання", ("z", "XII"): "Звільнення від покарання та його відбування", ("z", "XIII"): "Судимість", ("z", "XIII-1"): "Обмежувальні заходи",
    ("z", "XIV"): "Спеціальна конфіскація, примусові медичні заходи", ("z", "XV"): "Неповнолітні",
    ("o", "I"): "Проти основ національної безпеки", ("o", "II"): "Проти життя та здоров’я", ("o", "III"): "Проти волі, честі та гідності", ("o", "IV"): "Проти статевої свободи",
    ("o", "V"): "Проти виборчих, трудових та інших прав", ("o", "VI"): "Проти власності", ("o", "VII"): "У сфері господарської діяльності", ("o", "VIII"): "Проти довкілля",
    ("o", "IX"): "Проти громадської безпеки", ("o", "X"): "Проти безпеки виробництва", ("o", "XI"): "Проти безпеки руху та експлуатації транспорту",
    ("o", "XII"): "Проти громадського порядку та моральності", ("o", "XIII"): "Наркотики, здоров’я населення", ("o", "XIV"): "Державна таємниця, кордон, призов і мобілізація",
    ("o", "XV"): "Проти авторитету органів влади, журналістів", ("o", "XVI"): "Комп’ютерні злочини", ("o", "XVII"): "Службові та корупційні", ("o", "XVIII"): "Проти правосуддя",
    ("o", "XIX"): "Військові", ("o", "XX"): "Проти миру, воєнні злочини"}
# Рубрики-розділи без статті в назві, якщо інших рубрик у розділі немає
WHOLE = {"326": ("Комп’ютерні злочини", "361–363-1"), "375": ("Проти миру, безпеки людства та міжнародного правопорядку", "436–447")}
# Назви рубрик, які після скорочення звучать незграбно
NAMES = {"126": "Співучасники, їх відповідальність і добровільна відмова", "127": "Група осіб, організована група, злочинна організація", "255": "Проникнення у житло, інше приміщення чи сховище",
         "277": "Організовані групи та злочинні організації", "310": "Уживання наркотиків", "322": "Документи, печатки, штампи, спеціальні технічні засоби", "165": "Умовно-дострокове звільнення",
         "320": "Проти представників влади та осіб, які виконують службовий чи громадський обов’язок", "323": "Інші правопорушення проти авторитету органів влади", "340": "Неподання декларації"}
# Рубрики Великої Палати мають власну структуру: позиція → рубрика ККС (визначено за заголовком і текстом)
VP_ID = {407: 140, 501: 243, 502: 337, 503: 158, 504: 169, 1448: 279, 4692: 320, 6520: 162, 8833: 143, 9674: 337, 9996: 277, 9995: 375, 9994: 375, 11954: 260, 14454: 155, 14878: 263}
ROMAN = {"I": 1, "V": 5, "X": 10}


def roman(s: str) -> float:
    a, _, b = s.partition("-")
    v = [ROMAN[c] for c in a]
    return sum(-x if i + 1 < len(v) and v[i + 1] > x else x for i, x in enumerate(v)) + (int(b) / 10 if b else 0)


def rubric(cid: str, leaf: str):
    """Назва рубрики бази ВС → (коротка назва, статті «262–270» або «»)."""
    m = re.search(r"\s*\(([^()]*?\d[^()]*)\)\s*$", leaf)
    arts = ""
    if m and re.match(r"(?:[сc]тат\S*|ст\.?)\s*\d", m.group(1), re.I):
        arts = re.sub(r"^(?:[сc]тат\S*?|ст\.?)\s*(?=\d)|\s*КК$", "", m.group(1), flags=re.I).strip()
        if cid == "165":
            arts = "81, 81-1"  # у базі ВС описка «статт1 81»
        leaf = leaf[:m.start()]
    n = re.sub(r"\s+", " ", clean(leaf)).replace("'", "’").strip(" .")
    for a, b in ((r"Кримінальні правопорушення проти ", "проти "), (r"Кримінальні правопорушення, (?:що|які) посягають на ", "посягання на "), (r"Кримінальні правопорушення у сфері ", "у сфері "),
                 (r"Кримінальні правопорушення щодо ", ""), (r"Кримінальні правопорушення, (?:що полягають у|пов’язані з) ", "")):
        n = re.sub("^" + a, b, n)
    return n[:1].upper() + n[1:], arts


def mentioned(arts: str, text: str) -> list:
    """Статті рубрики, названі в тексті позиції: лише ті числа після «ст.», що належать переліку рубрики."""
    spans = [(num(a), num(b or a) if b else num(a)) for a, b in re.findall(r"(\d+(?:-\d+)?)(?:\s*–\s*(\d+(?:-\d+)?))?", arts)]
    found = {}
    for m in re.finditer(r"(?:\bст\.|\bстатт\w*|\bстатей)\s*(\d+(?:-\d+)?(?:(?:\s*,\s*|\s*[–—]\s*|\s+(?:і|та|або|чи)\s+)(?:ст\.\s*)?\d+(?:-\d+)?)*)(?=([^;]{0,60}))", text):
        if re.search(r"КПК|Закону|ЦК|КУпАП|Конвенц|Конституц", m.group(2)[:60]) and not re.search(r"^[^;]{0,25}\bКК\b", m.group(2)):
            continue
        for a in re.findall(r"\d+(?:-\d+)?", m.group(1)):
            if any(lo <= num(a) <= hi for lo, hi in spans):
                found[a] = found.get(a, 0) + 1
    return sorted(found, key=lambda a: (-found[a], num(a)))


def main(src: str) -> int:
    lpd = json.loads(Path(src).read_text(encoding="utf-8"))
    load = lambda f: json.loads((ROOT / f).read_text(encoding="utf-8"))  # noqa: E731
    have = {p["i"]: p for p in load("data/positions.json")["items"] + load("kpk.json")["p"] + load("data.json")["p"]}
    sect, rub, warn = {}, {}, []
    for cid, path in lpd["catPaths"].items():
        q = path.split(" > ")
        if len(q) < 4 or q[1] != "КРИМІНАЛЬНИЙ КОДЕКС УКРАЇНИ":
            continue
        part, no = "z" if q[2].startswith("ЗАГАЛЬНА") else "o", re.match(r"Розділ ([IVX]+(?:-\d)?)", q[3]).group(1)
        if (part, no) not in SECT:
            warn.append(f"новий розділ, дописати в SECT: {q[3]}")
        name, arts = WHOLE.get(cid) or (rubric(cid, q[-1]) if len(q) > 4 else ("Загальні питання розділу", ""))
        rub[cid] = (NAMES.get(cid, name), arts)
        sect.setdefault((part, no), []).append(cid)
    order = sorted(sect, key=lambda s: (s[0] == "o", roman(s[1])))
    first = lambda c: num(re.match(r"\d+(?:-\d+)?", rub[c][1]).group()) if rub[c][1] else 1e6  # noqa: E731
    keys = [c for s in order for c in sorted(sect[s], key=first)]
    add, idx, arts_fix = [], {}, {}
    for x in lpd["kks"] + lpd["vpCrim"]:
        if x["id"] in idx:
            continue
        ids = {str(c["id"]) for c in x.get("categories") or []}
        mine = {c for c in ids if c in rub}
        if x["id"] in VP_ID:
            mine.add(str(VP_ID[x["id"]]))
        if not mine:
            if any("кримінального права" in lpd["catPaths"].get(c, "") for c in ids):
                warn.append(f"ПП {x['id']}: позиція ВП без рубрики КК, дописати у VP_ID: {clean(x['title'])}")
            continue
        idx[x["id"]] = sorted(keys.index(c) for c in mine)
        single = [f"ст. {rub[c][1]} КК" for c in keys if c in mine and re.fullmatch(r"\d+(-\d+)?", rub[c][1])]
        if x["id"] in have:
            if miss := [a for a in single if a not in have[x["id"]]["r"]]:
                arts_fix[x["id"]] = miss
            continue
        title = re.sub(r"\s+", " ", re.sub(r"^\s*З ВІДСТУПОМ!\s*", "", clean(x["title"]))).strip()
        text = clean(x["text"])
        arts = list(single)
        for c in keys:
            if c in mine and rub[c][1] and not re.fullmatch(r"\d+(-\d+)?", rub[c][1]):
                arts += [f"ст. {a} КК" for a in mentioned(rub[c][1], title + "\n" + text)[:3] if f"ст. {a} КК" not in arts]
        docs = [doc(d) for d in x.get("documents") or [] if d.get("title") or d.get("doc_id")]
        add.append({"i": x["id"], "t": title, "x": text[:2000], "h": "", "c": "ВП" if (x.get("tag") or {}).get("title") == "Велика Палата" else "ККС", "m": x.get("mark") or "",
                    "a": (x.get("createdAt") or "")[:10], "d": docs[:3], "k": sorted({d[2] for d in docs[3:] if d[2]}), "r": arts[:6], "o": []})
    out = {"cut": lpd["exportedAt"][:10], "n": len(idx), "g": [[SECT.get(s, s[1]), s[0], [["k" + c, *rub[c]] for c in sorted(sect[s], key=first)]] for s in order], "i": idx, "a": arts_fix, "p": add}
    (ROOT / "kk.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"kk.json: позицій за КК {len(idx)}, додано {len(add)}, уточнено статтю в {len(arts_fix)} наявних, {(ROOT / 'kk.json').stat().st_size // 1024} КБ")
    for w in warn:
        print("!!", w)
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
