#!/usr/bin/env python3
"""Справи позицій застосунку для tools/kks_cites.py: «справа без «-к» ⇥ дата найранішого рішення».

    python3 -I tools/pos_cases.py pos_cases.tsv

Бере позиції з data.json, data/positions.json, kpk.json і kk.json. Запускати після kpk_export.py і kk_export.py.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(out: str) -> None:
    res = {}
    for f, key in (("data.json", "p"), ("data/positions.json", "items"), ("kpk.json", "p"), ("kk.json", "p")):
        for p in json.loads((ROOT / f).read_text(encoding="utf-8"))[key]:
            for d in p["d"]:
                c = re.sub(r"-к$", "", re.sub(r"\s+", "", d[2] or ""))
                if re.fullmatch(r"\d{1,4}/\d{1,6}/\d{2}", c) and d[1]:
                    res[c] = min(res.get(c, "9"), d[1])
    Path(out).write_text("".join(f"{c}\t{d}\n" for c, d in sorted(res.items())), encoding="utf-8")
    print(out, len(res), "справ")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
