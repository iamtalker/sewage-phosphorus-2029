"""2029년 새 기준에서 빠진 Ⅳ지역의 큰 처리장이 내보내는 인을 세어 data/zone4.json에 적는다.

    python zone4.py [rivers.json]
rivers.json은 earth-recovery 레포의 data/rivers.json(하천 964곳의 등급)이다. 없으면 앞서 적은 하천 수를 그대로 둔다.
"""
import json
import sys
from pathlib import Path

import build

HERE = Path(__file__).parent
YEARS = [2021, 2023, 2024, 2025]
# 안성천과 삽교호 쪽의 안쪽 시군. 결과를 보고 고른 묶음이라 다른 곳을 대표하지 않는다
INLAND = {'충남': ['천안시', '아산시', '예산군', '홍성군'], '경기': ['안성시', '평택시', '오산시', '수원시', '용인시', '의왕시']}


def total(ds):
    """[곳, 하루에 나가는 인 kg, 0.2보다 높은 곳을 0.2로 낮췄을 때 kg, 0.2를 넘는 곳]"""
    kg = lambda cap: round(sum(d['out'] * min(d['tp'], cap) for d in ds) / 1000, 1)
    return [len(ds), kg(1e9), kg(build.LIMIT), sum(d['tp'] > build.LIMIT for d in ds)]


def big(year, zones):
    return [d for d in build.rows(year) if d['zone'] in zones and d['cap'] >= 10000]


def inland(d):
    return d['gu'] in INLAND.get(build.key(d)[0], [])


def rivers(sites):
    """안쪽 시군과 나머지의 [지점, 2025년 총인이 '보통'(0.2)을 넘은 지점]"""
    here = {f'{s} {g}' for s, gs in INLAND.items() for g in gs}
    a = [x[3][2] for k, v in sites.items() if k in here for x in v]
    b = [x[3][2] for k, v in sites.items() if k not in here for x in v]
    return [[len(v), sum(x > .2 for x in v)] for v in (a, b)]


if __name__ == '__main__':
    path = HERE / 'data/zone4.json'
    old = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    z = big(2025, 'Ⅳ')
    out = {'years': {y: {'target': total(build.target(y)), 'zone4': total(big(y, 'Ⅳ'))} for y in YEARS}, 'inland': total([d for d in z if inland(d)]),
           'plants': sorted(([*build.key(d), round(d['out']), d['tp'], round(d['out'] * d['tp'] / 1000, 1), int(inland(d))] for d in z), key=lambda p: -p[5]),
           'rivers': rivers(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))['sites']) if len(sys.argv) > 1 else old.get('rivers')}
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print({k: v for k, v in out.items() if k != 'plants'})
