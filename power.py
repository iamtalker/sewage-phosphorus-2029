"""하수처리장이 물 1톤에 쓰는 전기를 크기와 하수가 비슷한 곳끼리 견주어 data/power.json에 적는다."""
import json
import math
import re
import statistics

from build import HERE, YEARS, key, number, table

TOE = .000229  # 전기 1 kWh. 자료의 총에너지에서 자체에너지를 빼면 이 값으로 셈한 전력과 같다
PEERS = 20
AGES = (2018, 2019, 2020, 2021), (2024, 2025)  # 앞 네 해와 뒤 두 해


def membrane(method):
    return bool(re.search('MBR|분리막', method.upper()))


def read(year):
    """하루 500톤 이상 처리장: {이름: 값들}"""
    head, body = table(year)
    at = lambda p: next((i for i, h in enumerate(head) if re.search(p, h)), None)
    two = lambda p: [i for i, h in enumerate(head) if p in h and '목표' not in h][:2]
    kwh, toe, own = at('총 ?전력'), at('총 ?에너지 ?사용량'), at('자체 ?에너지 ?사용량')
    (bod, bod_out), tn_out, tp_out = two('BOD'), two('T-N')[1], two('T-P')[1]
    out = {}
    for r in body:
        n = lambda i: number(r[i]) if i is not None else None
        cap, q = n(at('^시설용량')), n(at('^유입하수량'))
        if cap and q and cap >= 500:
            out[key({'sido': r[at('^시도')].strip(), 'gu': r[at('^시군구|^구군')].strip(), 'name': r[at('시설명')]})] = {
                'cap': cap, 'q': q, 'kwh': n(kwh) or 0, 'toe': n(toe) or 0, 'own': n(own) or 0, 'bod': n(bod) or 0, 'bod_out': n(bod_out),
                'tn_out': n(tn_out), 'tp_out': n(tp_out), 'how': r[at('^처리방법')].strip(), 'name': r[at('시설명')].strip(), 'u': (n(kwh) or 0) / q / 365}
    return out


def clean(by):
    """믿기 어려운 해를 뺀다: 전력이 없음, 그 처리장의 가운데값과 3배 넘게 다름, 앞 해와 똑같음, 들어온 하수가 거의 없거나 너무 묽음"""
    out = {y: {} for y in by}
    why = {}
    for k in {k for v in by.values() for k in v}:
        us = [by[y][k]['u'] for y in by if k in by[y] and by[y][k]['u']]
        mid, last = statistics.median(us) if us else 0, None
        for y in by:
            if k not in by[y]:
                continue
            x = by[y][k]
            bad = '없음' if not x['kwh'] else '튐' if not 1 / 3 < x['u'] / mid < 3 else '같음' if x['kwh'] == last else '묽음' if x['bod'] <= 10 or x['q'] / x['cap'] <= .1 else ''
            if bad:
                why[y, bad] = why.get((y, bad), 0) + 1
            else:
                out[y][k] = x
            last = x['kwh'] or last
    return out, why


def place(x):
    """비슷한지 재는 자리: 크기 3배 차이, 가동률 1.4배 차이, 들어온 하수의 BOD 1.4배 차이를 엇비슷한 거리로 본다"""
    return math.log10(x['cap']) / .5, math.log(x['q'] / x['cap']) / .35, math.log(x['bod']) / .35


def peers(now, n=PEERS):
    """{이름: (비슷한 곳들, 그 가운데값에 견준 배수, 가장 먼 곳까지의 거리)}. 막을 쓰는 곳은 막을 쓰는 곳끼리."""
    at = {k: place(x) for k, x in now.items()}
    out = {}
    for k, x in now.items():
        near = sorted((math.dist(at[k], at[j]), j) for j, z in now.items() if j != k and membrane(z['how']) == membrane(x['how']))[:n]
        out[k] = [j for _, j in near], x['u'] / statistics.median(now[j]['u'] for _, j in near), near[-1][0]
    return out


def changed(old, new, less=True):
    """앞 네 해의 어느 해보다도 뒤 두 해 모두 전력과 1톤당 전력이 25% 넘게 적은 곳(less=False면 많은 곳).
    자체 생산을 늘린 것뿐인 곳을 가리려고 총에너지도 2020년부터 같은 조건으로 본다."""
    both = [k for k in new[2025] if all(k in v and v[k]['kwh'] for v in (*old.values(), *new.values()))]

    def ok(k, i, years):
        a, z = [old[y][k][i] for y in years], [v[k][i] for v in new.values()]
        return max(z) < .75 * min(a) if less else min(z) > max(a) / .75
    return [k for k in both if ok(k, 'kwh', old) and ok(k, 'u', old) and ok(k, 'toe', (2020, 2021))], len(both)


def result():
    by = {y: read(y) for y in YEARS}
    ok, why = clean(by)
    near = {y: peers(ok[y]) for y in YEARS}
    now = ok[2025]
    order = sorted(now)
    no = {k: i for i, k in enumerate(order)}
    ratio = sorted(near[2025][k][1] for k in order)
    cut = lambda p: round(ratio[int(p * len(ratio))], 2)
    link = {}
    for a, z in ((2021, 2025), (2023, 2025), (2024, 2025)):
        both = [k for k in near[a] if k in near[z]]
        link[f'{a}-{z}'] = [round(statistics.correlation([math.log(near[a][k][1]) for k in both], [math.log(near[z][k][1]) for k in both]), 2), len(both)]
    four = [k for k in order if all(k in near[y] for y in YEARS[1:])]
    before = {y: read(y) for y in AGES[0]}  # 튀는 값도 그대로 두어 줄었다고 쉽게 말하지 않게 한다
    after = {y: ok[y] for y in AGES[1]}
    less, n = changed(before, after)
    more, _ = changed(before, after, False)
    mean = lambda k, v, i: statistics.mean(x[k][i] for x in v.values())
    every = before | {2023: by[2023]} | {y: by[y] for y in AGES[1]}
    down = [[*k[:2], now[k]['name'], now[k]['cap'], [[round(x[k]['kwh'] / 1000), round(x[k]['q']), x[k]['bod_out'], x[k]['tn_out']] if k in x else None for x in every.values()]]
            for k in sorted(less, key=lambda k: mean(k, after, 'kwh') - mean(k, before, 'kwh'))]
    return {'years': YEARS, 'spread': {p: cut(p) for p in (.1, .25, .75, .9)}, 'link': link,
            'always': [len(four), sum(all(near[y][k][1] > 1.5 for y in YEARS[1:]) for k in four), sum(all(near[y][k][1] < 1 / 1.5 for y in YEARS[1:]) for k in four)],
            'dropped': {y: sum(v for (z, _), v in why.items() if z == y) for y in YEARS}, 'changed': [n, len(less), len(more)], 'down_years': [*every], 'down': down,
            'saved': round(sum(mean(k, before, 'kwh') - mean(k, after, 'kwh') for k in less) / 1e6, 1),
            'plants': [[*k[:2], x['name'], round(x['cap']), round(x['q']), x['bod'], x['how'], round(100 * x['own'] / x['toe']) if x['toe'] else 0,
                        [round(ok[y][k]['u'], 2) if k in ok[y] else None for y in YEARS], round(near[2025][k][1], 2), round(near[2025][k][2], 1), [no[j] for j in near[2025][k][0]]] for k in order for x in [now[k]]]}


if __name__ == '__main__':
    d = result()
    (HERE / 'data/power.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print({k: v for k, v in d.items() if k not in ('plants', 'down')}, len(d['plants']))
    for p in d['down']:
        print(p)
