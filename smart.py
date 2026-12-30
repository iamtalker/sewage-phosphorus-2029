"""스마트 하수처리장 시범사업 17곳의 1톤당 전력이, 비슷한 다른 처리장보다 더 줄었는지 세어 data/smart.json에 적는다.
셈법은 결과를 보기 전에 정했다: 앞 2018~2020년, 뒤 2024~2025년, 비슷한 20곳은 크기·가동률·유입 BOD·앞선 값으로 고른다."""
import json
import math
import random
import statistics

from build import HERE
from power import place, read, membrane

SITES = {('충북', '영동군', '영동'): 2020, ('충남', '공주시', '공주'): 2020, ('경기', '여주시', '여주'): 2020, ('전북', '김제시', '김제'): 2020,
         ('경기', '광주시', '도척'): 2021, ('강원', '강릉시', '정동진'): 2021, ('전북', '무주군', '구천동'): 2021, ('전남', '구례군', '산동지리산온천'): 2021,
         ('경북', '의성군', '의성'): 2021, ('경남', '거창군', '가조'): 2021, ('부산', '강서구', '서부'): 2022, ('대구', '동구', '안심'): 2022,
         ('경기', '구리시', '갈매'): 2022, ('경기', '평택시', '이화'): 2022, ('전북', '남원시', '남원'): 2022, ('전북', '정읍시', '정읍'): 2022,
         ('경남', '창원시', '대산'): 2022}
BEFORE, AFTER = (2018, 2019, 2020), (2024, 2025)


def group(by, before, after, item='u'):
    """앞뒤 값이 모두 있는 처리장: {이름: (앞뒤 바뀐 정도의 로그, 비슷함을 재는 자리, 막 여부)}"""
    out = {}
    for k in sorted(set.intersection(*(set(by[y]) for y in before + after))):  # 실행할 때마다 같은 답이 나오게 차례를 정한다
        xs = [by[y][k] for y in before + after]
        us = [x[item] or 0 for x in xs]
        mid = statistics.median(us)
        if not mid or not all(1 / 3 < u / mid < 3 for u in us) or not all(x['bod'] > 10 for x in xs):
            continue
        a, z = [statistics.mean(by[y][k][item] for y in ys) for ys in (before, after)]
        x = by[before[-1]][k]
        out[k] = math.log(z / a), (*place(x), math.log(a) / .35), membrane(x['how'])
    return out


def compare(g, n=20):
    """{이름: 자기 변화 - 비슷한 곳들의 평균 변화}. 시범사업 17곳은 견줄 곳에서 뺀다."""
    pool = [k for k in g if k not in SITES]
    out = {}
    for k, (d, at, m) in g.items():
        near = sorted((math.dist(at, g[j][1]), j) for j in pool if j != k and g[j][2] == m)[:n]
        out[k] = d - statistics.mean(g[j][0] for _, j in near)
    return out


def test(by, before=BEFORE, after=AFTER, n=20, tries=20000, item='u', since=2020):
    """17곳의 평균 차이, 아무 처리장이나 같은 수만큼 뽑았을 때 그만큼 줄어 보일 확률"""
    g = group(by, before, after, item)
    c = compare(g, n)
    ours = [k for k in SITES if k in c and SITES[k] >= since]
    rest = [v for k, v in c.items() if k not in SITES]
    mean = statistics.mean(c[k] for k in ours)
    rng = random.Random(1)
    p = sum(statistics.mean(rng.sample(rest, len(ours))) <= mean for _ in range(tries)) / tries
    boot = sorted(statistics.mean(rng.choices([c[k] for k in ours], k=len(ours))) for _ in range(tries))
    pct = lambda v: round(100 * (math.exp(v) - 1), 1)
    return {'n': len(ours), 'own': pct(statistics.mean(g[k][0] for k in ours)), 'diff': pct(mean), 'median': pct(statistics.median(c[k] for k in ours)),
            'range': [pct(boot[int(tries * q)]) for q in (.025, .975)], 'p': round(p, 3), 'less': sum(c[k] < 0 for k in ours), 'pool': len(rest)}, g, c


def result():
    by = {y: read(y) for y in (2018, 2019, 2020, 2021, 2023, 2024, 2025)}
    for v in by.values():
        for x in v.values():
            x['all'] = x['toe'] / x['q']  # 사 온 전기에 스스로 만든 에너지를 더한 것. 2020년부터 있다
    main, g, c = test(by)
    rest = [v for k, v in c.items() if k not in SITES]
    far = math.log(.7)
    quick = lambda *a, **k: test(by, *a, tries=4000, **k)[0]
    checks = {'뒤를 2025년만': (BEFORE, (2025,)), '앞을 2018~2019년': ((2018, 2019), AFTER), '앞을 2020~2021년': ((2020, 2021), AFTER), '사업 전끼리 2018~2019→2021년': ((2018, 2019), (2021,))}
    pct = lambda v: round(100 * (math.exp(v) - 1))
    return {'main': main, 'checks': {k: quick(*a) for k, a in checks.items()} | {f'비슷한 곳 {n}곳': quick(n=n) for n in (10, 40)} | {'2021년에 뽑힌 13곳만': quick(since=2021)},
            'all': quick((2020, 2021), AFTER, item='all'), 'tn': quick(item='tn_out'), 'tp': quick(item='tp_out'),
            'far': [sum(c[k] <= far for k in SITES if k in c), sum(k in c for k in SITES), sum(v <= far for v in rest), len(rest)],
            'sites': [[*k[:2], by[2025][k]['name'], y, [round(by[z][k]['u'], 3) if k in by[z] else None for z in by], pct(g[k][0]) if k in g else None, pct(c[k]) if k in c else None,
                       [round(100 * by[z][k]['own'] / by[z][k]['toe']) for z in (2021, 2025)]] for k, y in SITES.items()], 'years': [*by]}


if __name__ == '__main__':
    d = result()
    (HERE / 'data/smart.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    for k, v in d.items():
        if k == 'sites':
            for x in sorted(v, key=lambda x: (x[6] is None, x[6])): print(x)
        elif k == 'checks':
            for i in v.items(): print(*i)
        else: print(k, v)
