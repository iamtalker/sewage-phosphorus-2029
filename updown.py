"""처리장 바로 위와 아래의 하천에서 잰 총인을 견주어 data/updown.json에 적는다.

    python updown.py net.raw
net.raw는 물환경 수질측정망(공공데이터포털 15111319)의 묶음 파일이다. 같은 물줄기의 본류에 위와 아래 지점이 모두 있는 곳만 고른다.
"""
import io
import json
import re
import statistics as st
import sys
import zipfile
from pathlib import Path

import build

HERE = Path(__file__).parent
YEARS = range(2016, 2026)
# 시군, 처리장, 위 지점, 아래 지점
PAIRS = [('수원시', '수원', '1101A60', '1101A62'), ('오산시', '오산', '1101A45', '1101A47'), ('안성시', '안성', '1101A05', '1101A10'), ('용인시', '용인레스피아', '1016A30', '1016A32')]


def months(raw):
    """{지점: {(해, 달): (총인, 유량)}}. 0은 재지 않은 것으로 본다"""
    want, out = {n for p in PAIRS for n in p[2:]}, {}
    with zipfile.ZipFile(raw) as z:
        for y in (n for n in z.namelist() if n.endswith('.zip')):
            with zipfile.ZipFile(io.BytesIO(z.read(y))) as inner:
                for f in inner.namelist():
                    if m := re.search(r'(\d{4})_(\d\d)\.geojson$', f):
                        for p in (x['properties'] for x in json.loads(inner.read(f).decode('utf-8-sig'))['features']):
                            if p['PTNO'] in want and (tp := float(p['ITEMTP'] or 0)) > 0:
                                out.setdefault(p['PTNO'], {})[int(m[1]), int(m[2])] = tp, float(p['ITEMAMNT'] or 0)
    return out


def pair(m, gu, name, up, down):
    d = next(d for d in build.rows(2025) if d['gu'] == gu and d['name'] == name)
    both = sorted(set(m[up]) & set(m[down]))
    year = {y: [round(st.mean(m[s][k][0] for k in both if k[0] == y), 3) for s in (up, down)] for y in YEARS if sum(k[0] == y for k in both) >= 9}
    last = [k for k in both if k[0] >= 2021]
    flow = [m[down][k][1] for k in both if k[0] == 2025 and m[down][k][1] > 0]
    return {'gu': gu, 'name': name, 'zone': d['zone'], 'tp': d['tp'], 'out': round(d['out']), 'years': year,
            'months': [sum(m[down][k][0] > m[up][k][0] for k in last), len(last)],
            'share': round(d['out'] / 86400 / st.median(flow), 2) if len(flow) >= 9 else None}


if __name__ == '__main__':
    m = months(sys.argv[1])
    out = [pair(m, *p) for p in PAIRS]
    (HERE / 'data/updown.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    for o in out:
        print(o)
