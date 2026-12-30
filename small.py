"""하루 500톤 미만 처리장의 연평균이 지금 기준을 넘는지 세어 data/small.json에 적는다."""
import json
import re

from build import HERE, YEARS, key, number, table

ITEMS = {'BOD': 'BOD', 'SS': 'SS', 'T-N': '총질소', 'T-P': '총인'}


def limits(cap, zone=''):
    """하수도법 시행규칙 별표 1. 수변구역은 50톤 미만이어도 50톤 이상의 기준을 쓴다(비고 4)."""
    big = cap >= 50 or '수변' in zone
    return {'BOD': 10, 'SS': 10, 'T-N': 20 if big else 40, 'T-P': 2 if big else 4}


def plants(year):
    """{이름: (용량, {항목: 연평균})}. 물이 들어온 곳만."""
    head, body = table(year)
    at = lambda p: next(i for i, h in enumerate(head) if re.search(p, h))
    col = {n: [i for i, h in enumerate(head) if n in h and '목표' not in h][1] for n in ITEMS}
    out = {}
    for r in body:
        cap, q = number(r[at('^시설용량')]), number(r[at('^유입하수량')])
        if cap and q and cap < 500:
            k = key({'sido': r[at('^시도')].strip(), 'gu': r[at('^시군구|^구군')].strip(), 'name': r[at('시설명')]})
            v = {n: number(r[i]) for n, i in col.items()}
            out[k] = cap, {n: x for n, x in v.items() if x is not None}, [n for n, x in limits(cap, r[at('지역구분')]).items() if (v[n] or 0) > x]
    return out


def result():
    by = {y: plants(y) for y in YEARS}
    jeju = sorted({k for y in YEARS for k in by[y] if k[0] == '제주'})
    count = lambda y, f: [sum(f(k) for k in by[y]), sum(bool(v[2]) for k, v in by[y].items() if f(k))]
    far = {y: [k for k, v in plants(y).items() if k[0] != '제주' and v[2]] for y in (2018, 2019, 2020, 2021)}  # 2021년만 유난히 많았던 것이 아닌지 본다
    return {'years': YEARS, 'before': {y: len(v) for y, v in far.items()}, 'wonju': sum(k[1] == '원주시' for k in far[2021]), 'jeju': {y: count(y, lambda k: k[0] == '제주') for y in YEARS}, 'rest': {y: count(y, lambda k: k[0] != '제주') for y in YEARS},
            'plants': [[k[1], k[2], [[by[y][k][0], by[y][k][1], by[y][k][2]] if k in by[y] else None for y in YEARS]] for k in jeju],
            'rest_now': [[*k, v[0], v[1], v[2]] for k, v in by[2025].items() if k[0] != '제주' and v[2]],
            'often': [sum(sum(bool(by[y][k][2]) for y in YEARS if k in by[y]) >= 3 for k in {k for y in YEARS for k in by[y] if f(k)}) for f in (lambda k: k[0] == '제주', lambda k: k[0] != '제주')]}


if __name__ == '__main__':
    d = result()
    (HERE / 'data/small.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print({k: v for k, v in d.items() if k != 'plants'})
    for p in d['plants']:
        print(p[0], p[1], [(x[2], x[1]) if x else None for x in (p[2][0], p[2][-1])])
