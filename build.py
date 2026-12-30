"""2029년 12월부터 총인 기준이 0.2 mg/L가 되는 하수처리장을 골라 data/result.json에 적는다."""
import csv
import io
import json
import re
import statistics
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
YEARS = [2020, 2021, 2023, 2024, 2025]  # 2019년 파일은 총인이 모두 소수 한 자리로 반올림되어 있고, 2022년 파일은 2021년 파일과 똑같아 쓰지 않는다
LIMIT = 0.2
SHORT = {'강원특별자치도': '강원', '강원도': '강원', '경기도': '경기', '경상남도': '경남', '경상북도': '경북', '전라남도': '전남', '전라북도': '전북',
         '전북특별자치도': '전북', '충청남도': '충남', '충청북도': '충북', '세종특별자치시': '세종', '제주특별자치도': '제주', '전남광주통합특별시': '전남'}


def number(x):
    try:
        return float((x or '').strip().replace(',', ''))
    except ValueError:
        return None


def table(year):
    """(머리글, 줄들)"""
    raw = (HERE / f'work/years/{year}.raw').read_bytes()
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('cp949', 'replace')
    head, *body = csv.reader(io.StringIO(text.lstrip('\ufeff')))
    return [h.strip() for h in head], body


def rows(year):
    head, body = table(year)
    at = lambda p: next(i for i, h in enumerate(head) if re.search(p, h))
    tp = [i for i, h in enumerate(head) if 'T-P' in h]  # 앞이 들어온 물, 뒤가 나간 물
    col = {'sido': at('^시도'), 'gu': at('^시군구|^구군'), 'name': at('시설명'), 'addr': at('소재지'), 'cap': at('^시설용량'),
           'out': at('^방류량'), 'zone': at('지역구분'), 'tp': tp[1]}
    for r in body:
        d = {k: r[i].strip() for k, i in col.items()}
        z = re.search('[ⅠⅡⅢⅣ]', d['zone'])
        d |= {k: number(d[k]) for k in ('cap', 'out', 'tp')} | {'zone': z[0] if z else ''}
        if d['cap'] and d['out'] and d['tp'] is not None:
            yield d


def key(d):
    sido = SHORT.get(d['sido'], d['sido'][:2])
    name = re.sub(r'[\s()]|공공|하수|처리|시설|물재생센터|수질복원센터|장$', '', d['name'])
    return sido, d['gu'], name or re.sub(r'\s', '', d['name'])


def target(year):
    """Ⅱ·Ⅲ지역이고 시설용량이 하루 1만 톤 이상인 곳"""
    return [d for d in rows(year) if d['zone'] in ('Ⅱ', 'Ⅲ') and d['cap'] >= 10000]


def load(ds, cap=None):
    """하루에 나가는 인(kg). cap이 있으면 그보다 높은 곳만 cap으로 낮춘다."""
    return sum(d['out'] * (d['tp'] if cap is None else min(d['tp'], cap)) for d in ds) / 1000


def seoul():
    """서울 물재생센터의 하루 총인: {(센터, 처리장, 해): [값]}. 2026년 2월 탄천은 방류 칸에 들어온 하수의 값이 적혀 있어 뺀다."""
    out = {}
    for r in csv.DictReader(io.StringIO((HERE / 'work/seoul.csv').read_bytes().decode('cp949', 'replace'))):
        name, day, v = r['물재생센터명칭'][:2], r['측정일자'], number(r['TP'])
        if r['계통구분'] == '방류' and v is not None and (name, day[:7]) != ('탄천', '2026/02'):
            out.setdefault((name, r['처리장구분'].replace('처리장 구분없음', '전체'), int(day[:4])), []).append(v)
    return out


UNITS = [('서남', '전체'), ('난지', '전체'), ('탄천', '제1처리장'), ('탄천', '제2처리장'), ('중랑', '제1처리장'), ('중랑', '제3처리장')]  # 중랑 2, 4는 1, 3과 값이 같은 해가 많다


def daily():
    """새 기준을 받을 처리장의 하루 총인: {이름: [값]}. 300일 넘게 잰 해만."""
    out = {}
    z = zipfile.ZipFile(HERE / 'work/15088167.raw')
    for info in z.infolist():
        t = list(csv.reader(io.StringIO(z.read(info).decode('cp949', 'replace'))))
        c = next(i for i, h in enumerate(t[0]) if '방류수(T-P)' in h)
        out[f'대구 {len(out) + 1}번째 파일 2025'] = [number(r[c]) for r in t[1:] if len(r) > c]
    for (name, unit, y), v in seoul().items():
        if (name, unit) in UNITS and 2021 <= y <= 2025:
            out[f'{name} {unit} {y}'] = v
    import openpyxl
    for w in openpyxl.load_workbook(io.BytesIO((HERE / 'work/15094255.raw').read_bytes()), read_only=True):
        c, last, v = None, 0, []
        for r in w.iter_rows(values_only=True):
            if r and str(r[0]).strip() == '일':
                c, last = [i for i, x in enumerate(r) if str(x).strip() == 'T-P'][1], 0
            elif c and r[0] == last + 1:  # 1일부터 차례로 이어지는 줄만. 달 끝의 합계 줄은 뺀다
                last += 1
                v.append(r[c] if isinstance(r[c], (int, float)) else None)
        out[f'구미 {w.title.strip()}'] = v
    out = {k: [x for x in v if x is not None] for k, v in out.items()}
    return {k: v for k, v in out.items() if len(v) > 300}


def result():
    by = {y: {key(d): d for d in target(y)} for y in YEARS}
    every = {y: {} for y in YEARS}
    for y in YEARS:
        for d in rows(y):
            every[y].setdefault(key(d), d)
    now = by[2025]
    plants = [[k[0], k[1], d['name'], d['zone'], d['cap'], d['out'], [every[y][k]['tp'] if k in every[y] else None for y in YEARS]]
              for k, d in sorted(now.items(), key=lambda x: -x[1]['tp'])]
    big = {y: [d for d in rows(y) if d['zone'] in ('Ⅱ', 'Ⅲ') and d['cap'] >= 500] for y in (2024, 2025)}
    first = [d['tp'] for d in rows(2024) if d['zone'] == 'Ⅰ' and d['cap'] >= 500]
    two = lambda y: [d for k, d in by[y].items() if k[0] == '서울' and k[2] in ('중랑', '서남')]
    this = {f'{n} {u}': seoul().get((n, u, 2026)) for n, u in UNITS}
    return {'years': YEARS, 'plants': plants,
            'load': {y: [len(target(y)), round(load(target(y)), 1), round(load(two(y)), 1)] for y in YEARS},
            'share': {y: round(sum(d['out'] for d in target(y)) / sum(d['out'] for d in big[y]), 4) for y in big},
            'flow': {y: round(sum(d['out'] for d in target(y))) for y in big},
            'if': {y: {c: round(load(target(y), float(c)), 1) for c in ('0.2', '0.1', '0.052')} for y in big},
            'zone1': [len(first), round(statistics.mean(first), 4)],
            'daily': {k: [round(statistics.mean(v), 3), len(v), sum(x > LIMIT for x in v), max(v)] for k, v in daily().items()},
            '2026': {k: [round(statistics.mean(v), 3), len(v), sum(x > LIMIT for x in v)] for k, v in this.items() if v}}


if __name__ == '__main__':
    d = result()
    (HERE / 'data/result.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print({k: v for k, v in d.items() if k not in ('plants', 'daily')})
    print(len(d['plants']), '빈 해가 있는 곳:', [(p[0], p[1], p[2], p[6]) for p in d['plants'] if None in p[6]])
    for k, v in sorted(d['daily'].items(), key=lambda x: x[1][0]): print(k, *v)
