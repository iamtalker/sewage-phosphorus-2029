"""전국에서 번호가 이어지는 하천 지점의 짝을 모으고, 사이에 있는 하수처리장이 내보내는 총인에 따라 아래가 얼마나 높은지 세어 data/updown_all.json에 적는다.

    python updown_all.py net.pkl adm.geojson facility.csv ww.json <earth-recovery 폴더>
net.pkl       물환경 수질측정망(공공데이터포털 15111319)을 지점과 달마다 한 줄로 편 표
adm.geojson   vuski/admdongkor의 행정동 경계
facility.csv  한강홍수통제소 환경기초시설정보(공공데이터포털 15146054). 전국 시설의 TM 좌표
ww.json       OpenStreetMap의 man_made=wastewater_plant(Overpass 응답). 위에서 못 찾은 곳만 여기서 찾는다
짝과 묶음을 정하는 규칙은 결과를 보기 전에 정했다. numpy와 pandas가 필요하다.
"""
import csv
import io
import json
import math
import re
import sys
from pathlib import Path

import build

HERE = Path(__file__).parent
SHIFT = .245 / 111, .029 / 89  # 옛 좌표계와 지금 좌표계의 차이. OSM과 겹치는 61곳의 가운데값
SMALL = 5000  # 하루에 이보다 적게 내보내는 처리장은 보지 않는다


def km(a, b):
    return math.hypot((a[0] - b[0]) * 111, (a[1] - b[1]) * 89)


def degrees(x, y):
    """옛 TM 중부원점(베셀 타원체, 북위 38도 동경 127도, 더한 값 200000과 500000)을 위도와 경도로"""
    a, f = 6377397.155, 1 / 299.1528128
    e = 2 * f - f * f
    ep = e / (1 - e)
    arc = lambda p: a * ((1 - e / 4 - 3 * e**2 / 64) * p - (3 * e / 8 + 3 * e**2 / 32) * math.sin(2 * p) + 15 * e**2 / 256 * math.sin(4 * p))
    m = arc(math.radians(38)) + y - 500000
    p = m / a
    for _ in range(6):
        p -= (arc(p) - m) / (a * (1 - e) / (1 - e * math.sin(p)**2)**1.5)
    n, r = a / math.sqrt(1 - e * math.sin(p)**2), a * (1 - e) / (1 - e * math.sin(p)**2)**1.5
    d, t, c = (x - 200000) / n, math.tan(p)**2, ep * math.cos(p)**2
    return (math.degrees(p - n * math.tan(p) / r * (d * d / 2 - (5 + 3 * t + 10 * c) * d**4 / 24)) + SHIFT[0],
            127 + math.degrees((d - (1 + 2 * t + c) * d**3 / 6) / math.cos(p)) + SHIFT[1])


def group(tp):
    return '없음' if tp is None else '0.1이하' if tp <= .1 else '0.1~0.2' if tp <= .2 else '0.2초과'


def between(p, u, v):
    """처리장 p가 두 지점 사이에 있다고 볼 것인가"""
    gap = km(u, v)
    return km(p, u) + km(p, v) <= max(1.25 * gap, gap + 2)


def lots(address):
    return set(re.findall(r'([가-힣]+\d*[가-힣]*[동리가])\s*산?\s*(\d+(?:-\d+)?)', address))


def clean(name):
    return re.sub(r'[\s()]|공공|하수|처리|시설|물재생센터|수질복원센터|종말|장$', '', name)


def plants(adm, facility, ww, place):
    import numpy as np
    area = {}
    for f in json.loads(Path(adm).read_text(encoding='utf-8'))['features']:
        p, g = f['properties'], f['geometry']
        polys = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        area.setdefault(place(p['sidonm'], p['sggnm']), []).append((p['adm_nm'].split()[-1], [np.array(q[0]) for q in polys]))

    def away(pt, polys):
        """경계까지의 거리(km). 안이면 0"""
        near = 9e9
        for q in polys:
            x, y = q[:, 0], q[:, 1]
            x2, y2 = np.roll(x, -1), np.roll(y, -1)
            with np.errstate(all='ignore'):
                if (((y > pt[0]) != (y2 > pt[0])) & (pt[1] < (x2 - x) * (pt[0] - y) / (y2 - y) + x)).sum() % 2:
                    return 0
            near = min(near, np.hypot((x - pt[1]) * 89, (y - pt[0]) * 111).min())
        return near

    raw = Path(facility).read_bytes()
    known = []
    for r in csv.DictReader(io.StringIO(raw.decode('utf-8-sig' if raw[:3] == b'\xef\xbb\xbf' else 'cp949', 'replace'))):
        x, y = build.number(r['TM X좌표']), build.number(r['TM Y좌표'])
        if x and y:
            known.append((*degrees(x, y), clean(r['환경기초시설명']), r['주소'] or r['행정구역명'], r['환경기초시설코드'][4]))
    osm = [(e.get('center', e)['lat'], e.get('center', e)['lon'], e['tags'].get('name', '')) for e in json.loads(Path(ww).read_text(encoding='utf-8'))['elements']]
    old = {}
    for y in build.YEARS:
        for d in build.rows(y):
            old.setdefault(build.key(d), set()).add(d['addr'])
    root = lambda s: re.sub(r'\d|제|·.*|동$|읍$|면$|리$', '', s)
    found, lost = [], []
    for d in build.rows(2025):
        if d['out'] < SMALL:
            continue
        k = build.key(d)
        words = [re.sub(r'[(),]', ' ', a).split() for a in sorted(old[k])]
        towns = sorted({g for w in words if len(w) > 1 for g in [place(w[0], ' '.join(w[1:3]))] if g in area} | {g for g in [f'{k[0]} {d["gu"]}'] if g in area})
        inside = lambda pt: any(away(pt, q) <= 1.5 for g in towns for _, q in area[g])
        lot = set().union(*map(lots, old[k]))
        hit = [f for f in known if lot & lots(f[3]) and inside(f)] or [f for f in known if f[2] == k[2] and inside(f)]
        if hit and max(km(hit[0], f) for f in hit) >= 1.5:
            hit = [f for f in hit if f[4] == 'W']
        if not hit or max(km(hit[0], f) for f in hit) >= 1.5:
            dong = [q for w in words for t in w[1:] if len(t) > 1 and t[-1] in '읍면동가' for g in towns for n, q in area[g] if n == t or (root(n) == root(t) and len(root(t)) > 1)]
            hit = [f for f in osm if len(k[2]) > 1 and k[2][:2] in f[2] and inside(f)] or [f for f in osm if any(away(f, q) <= 1.5 for q in dong)]
        if hit and max(km(hit[0], f) for f in hit) < 1.5:
            found.append((hit[0][:2], d))
        else:
            lost.append(k)
    return found, lost


def pairs(table, found):
    import pandas as pd
    r = pd.read_pickle(table)
    r = r[(r.type != '호소') & r.year.between(2021, 2025)].drop_duplicates(['no', 'year', 'month'])
    for c in ('tp', 'tn', 'lat', 'lon'):
        r[c] = pd.to_numeric(r[c], errors='coerce')
    streams, value = {}, {}
    for no, g in r.groupby('no'):
        m = re.match(r'^(\D+?)(\d+)$', re.sub(r'<[^>]+>|\s*\(\d{4}\)', '', g['name'].iloc[-1]).strip())
        if m:
            streams.setdefault((m[1], no[:2]), {})[int(m[2])] = (g.lat.iloc[-1], g.lon.iloc[-1]), no
            value[no] = g.set_index(['year', 'month'])
    out = []
    for (name, _), s in streams.items():
        for i in s:
            if i + 1 not in s or not .3 <= km(s[i][0], s[i + 1][0]) <= 25:
                continue
            both = [pd.concat([value[s[j][1]][c][lambda x: x > 0] for j in (i, i + 1)], axis=1, join='inner') for c in ('tp', 'tn')]
            if min(map(len, both)) < 36:  # 다섯 해 가운데 세 해 치
                continue
            here = [d for p, d in found if between(p, s[i][0], s[i + 1][0])]
            flow = sum(d['out'] for d in here)
            tp = sum(d['out'] * d['tp'] for d in here) / flow if here else None
            out.append([name, i, ', '.join(d['name'] for d in here), round(flow), tp and round(tp, 3), *(round(float(b.iloc[:, j].mean()), 3) for b in both for j in (0, 1))])
    return out


def contrast(rows, col):
    """0.2 초과와 0.1 이하의 (아래 - 위) 가운데값 차이와, 물줄기를 통째로 다시 뽑아 구한 95% 범위"""
    import numpy as np
    rng, pick = np.random.default_rng(1), {}
    for r in rows:
        if (g := group(r[4])) in ('0.2초과', '0.1이하'):
            pick.setdefault(r[0], []).append((g == '0.2초과', r[col + 1] - r[col]))
    pick = [np.array(v) for v in pick.values()]

    def gap(a):
        return np.median(a[a[:, 0] == 1, 1]) - np.median(a[a[:, 0] == 0, 1])
    boot = [gap(np.concatenate([pick[i] for i in rng.integers(0, len(pick), len(pick))])) for _ in range(4000)]
    return [round(float(x), 3) for x in (gap(np.concatenate(pick)), *np.percentile(boot, [2.5, 97.5]))]


if __name__ == '__main__':
    from statistics import median
    sys.path.insert(0, sys.argv[5])
    from build_region import place
    found, lost = plants(*sys.argv[2:5], place)
    rows = pairs(sys.argv[1], found)

    def table(rs):
        by = {}
        for r in rs:
            by.setdefault(group(r[4]), []).append(r)
        return {g: [len(v), round(median(r[6] - r[5] for r in v), 3), sum(r[6] > r[5] for r in v), round(median(r[8] - r[7] for r in v), 2)] for g, v in by.items()}
    picked = {('황구지천', 3), ('오산천', 5), ('안성천', 1), ('경안천', 3)}
    big = [r for r in rows if r[3] >= 30000]
    out = {'plants': [len(found), len(lost)], 'groups': table(rows), 'big': table(big), 'diff': contrast(rows, 5), 'diff_big': contrast(big, 5), 'nitrogen_big': contrast(big, 7),
           'diff_without_picked': contrast([r for r in rows if (r[0], r[1]) not in picked], 5), 'diff_clean_above': contrast([r for r in rows if r[5] <= .1], 5),
           'pairs': sorted((r for r in rows if r[4] is not None), key=lambda r: r[5] - r[6])}
    (HERE / 'data/updown_all.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    for k, v in out.items():
        if k != 'pairs':
            print(k, v)
