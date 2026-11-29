"""«Чи жива позиція»: як пізніші постанови ККС і ВП ВС посилаються на справи, у яких ухвалено позиції бази.

Вхід (на комп'ютері з текстами): kksall.tsv (id, суд, вид, категорія, справа, дата, файл), тека kks_txt/{id}.txt
(повні тексти постанов і окремих думок ККС і ВП, відкриті дані ДСА), pos_cases.tsv (справа без «-к», дата позиції).
Вихід — kks-cites.txt: «справа|кількість|перша дата|остання дата|id:дата:тип,…(до 5 останніх)|id:дата,…(з «відступ…» поруч)».
Рахуються лише документи пізніші за позицію й в інших справах; одна постанова — одне посилання.

    python3 -I tools/kks_cites.py kksall.tsv kks_txt pos_cases.tsv kks-cites.txt
"""
import sys, re, os, collections

def main(meta, txtdir, poscases, out):
    T = {('9941', '2'): 'K', ('9951', '2'): 'V', ('9941', '10'): 'k', ('9951', '10'): 'v'}
    M = {}
    for l in open(meta, encoding='utf-8'):
        f = l.rstrip('\n').split('\t')
        if len(f) >= 6 and (f[1], f[2]) in T: M[f[0]] = (f[4].strip().removesuffix('-к'), f[5], T[(f[1], f[2])])
    P = {}
    for l in open(poscases, encoding='utf-8'):
        c, d = l.rstrip('\n').split('\t'); P[c] = d
    num = re.compile(r'(?<![\d/])(\d{1,4}/\d{1,6}/\d{2})(?:-к)?(?![\d/])')
    dep = re.compile(r'відступ\w*|відійти від', re.I)
    cites = collections.defaultdict(dict); depd = collections.defaultdict(dict)
    files = 0
    for fn in os.listdir(txtdir):
        i = fn[:-4]
        if i not in M: continue
        own, dt, ty = M[i]
        t = open(os.path.join(txtdir, fn), encoding='utf-8').read()
        t = t.split('\n', 2)[-1]  # без рядка «Джерело»
        files += 1
        for m in num.finditer(t):
            c = m.group(1)
            if c not in P or c == own or dt <= P[c]: continue
            cites[c][i] = (dt, ty)
            if dep.search(t[max(0, m.start() - 400): m.end() + 400]): depd[c][i] = dt
    with open(out, 'w', encoding='utf-8') as f:
        f.write(f"# ДСА, відкриті дані ЄДРСР (CC BY); посилання постанов ККС і ВП ВС на справи позицій; текстів {files}; по {max(v[1] for v in M.values())}\n")
        for c in sorted(cites):
            L = sorted(cites[c].items(), key=lambda kv: kv[1][0])
            last = ','.join(f"{i}:{d.replace('-', '')}:{ty}" for i, (d, ty) in L[-5:])
            dp = ','.join(f"{i}:{d.replace('-', '')}" for i, d in sorted(depd[c].items(), key=lambda kv: kv[1])[-5:])
            f.write(f"{c}|{len(L)}|{L[0][1][0].replace('-', '')}|{L[-1][1][0].replace('-', '')}|{last}|{dp}\n")
    print(out, len(cites), 'справ із посиланнями з', len(P), '; текстів', files)

if __name__ == '__main__':
    main(*sys.argv[1:5])
