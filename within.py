"""같은 처리장이 내보내는 총인이 바뀌었을 때 (아래 - 위) 하천 총인도 바뀌었는지 센다. 셈법은 결과를 보기 전에 정했다.
    python within.py net.pkl     (updown_all.py와 같은 표. 짝은 data/updown_all.json)"""
import itertools, json, re, sys
from pathlib import Path
import numpy as np, pandas as pd
import build
HERE = Path(__file__).parent; A, B = (2020, 2021), (2024, 2025)


def load(table):
    r = pd.read_pickle(table)
    r = r[(r.type != '호소') & r.year.isin(A + B)].drop_duplicates(['no', 'year', 'month'])
    for c in ('tp', 'tn'):
        r[c] = pd.to_numeric(r[c], errors='coerce')
    st = {}
    for no, g in r.groupby('no'):
        m = re.match(r'^(\D+?)(\d+)$', re.sub(r'<[^>]+>|\s*\(\d{4}\)', '', g['name'].iloc[-1]).strip())
        if m:
            st.setdefault((m[1], int(m[2])), []).append(g.set_index(['year', 'month']))
    plant = {y: {} for y in A + B}
    for y in A + B:
        for d in build.rows(y):
            plant[y].setdefault(build.key(d), []).append((d['out'], d['tp']))
    name = {}  # 짝에는 처리장 이름만 있어, 2025년 방류량의 합이 같은 것으로 시군까지 찾는다
    for d in build.rows(2025):
        name.setdefault(d['name'], []).append((d['out'], build.key(d)))
    return st, plant, name


def table(st, plant, name, pairs):
    out, skip = [], {}
    def no(w): skip[w] = skip.get(w, 0) + 1
    for p in pairs:
        up, dn = st.get((p[0], p[1]), []), st.get((p[0], p[1] + 1), [])
        if len(up) != 1 or len(dn) != 1: no('지점 이름이 겹침'); continue
        hit = [c for c in itertools.product(*(name[n] for n in p[2].split(', '))) if round(sum(a for a, _ in c)) == p[3]]
        if len(hit) != 1: no('처리장을 가리지 못함'); continue
        names = [k for _, k in hit[0]]
        if any(len(plant[y].get(n, [])) != 1 for y in A + B for n in names): no('처리장의 값이 없는 해'); continue
        x = []
        for per in (A, B):
            q = [plant[y][n][0] for y in per for n in names]; w = sum(a for a, _ in q); x.append(sum(a * b for a, b in q) / w if w else None)
        if None in x: no('방류량 없음'); continue
        v = {}
        for c in ('tp', 'tn'):
            t = pd.concat([up[0][c], dn[0][c]], axis=1, join='inner').dropna(); t = t[(t > 0).all(axis=1)]; yr = t.index.get_level_values(0)
            s = [t[yr.isin(per)] for per in (A, B)]
            v[c] = None if min(map(len, s)) < 12 else [(float(a.iloc[:, 0].mean()), float(a.iloc[:, 1].mean())) for a in s]
        if not v['tp'] or not v['tn']: no('잰 달이 모자람'); continue
        gap = lambda c: (v[c][1][1] - v[c][1][0]) - (v[c][0][1] - v[c][0][0])
        out.append(dict(stream=p[0], no=p[1], names=p[2], flow=p[3], x0=x[0], x1=x[1], dx=x[1] - x[0], gap0=v['tp'][0][1] - v['tp'][0][0], gap1=v['tp'][1][1] - v['tp'][1][0], dy=gap('tp'), up=v['tp'][1][0] - v['tp'][0][0], dn=gap('tn')))
    return pd.DataFrame(out), skip


slope = lambda x, y: float(np.polyfit(x, y, 1)[0])


def boot(d, col, n=4000):
    rng, g = np.random.default_rng(1), [q[['dx', col]].to_numpy() for _, q in d.groupby('stream')]
    b = [slope(*np.concatenate([g[i] for i in rng.integers(0, len(g), len(g))]).T) for _ in range(n)]
    return [round(float(v), 3) for v in (slope(d.dx, d[col]), *np.percentile(b, [2.5, 97.5]))]


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    d, skip = table(*load(sys.argv[1]), json.loads((HERE / 'data/updown_all.json').read_text(encoding='utf-8'))['pairs'])
    rng = np.random.default_rng(2); s = slope(d.dx, d.dy); z = np.array([slope(rng.permutation(d.dx), d.dy) for _ in range(10000)])
    out = {'n': len(d), 'streams': d.stream.nunique(), 'skip': skip, 'slope': boot(d, 'dy'), 'fake_up': boot(d, 'up'), 'fake_tn': boot(d, 'dn'), 'perm_p': float((abs(z) >= abs(s)).mean()),
           'spearman': round(float(d.dx.corr(d.dy, method='spearman')), 3), 'leave_one': [round(f([slope(d.dx.drop(i), d.dy.drop(i)) for i in d.index]), 3) for f in (min, max)]}
    J = {(p[0], p[1]): p for p in json.loads((HERE / 'data/updown_all.json').read_text(encoding='utf-8'))['pairs']}
    # 아래 값이 위의 값과 처리장 값 사이 어디쯤인가 = 처리장 물이 섞이는 몫의 어림. 그만큼 이어진다면 기울기가 얼마여야 하나
    e = [(x, x * np.clip((q[6] - q[5]) / (q[4] - q[5]), 0, 1)) for x, q in ((x, J[s, n]) for x, s, n in zip(d.dx, d.stream, d.no)) if q[4] - q[5] > .05]
    out['expected'] = [round(slope(*np.array(e).T), 3), len(e)]
    for k, v in out.items(): print(k, v)
    for lab, q in (('0.05 넘게 낮춤', d[d.dx < -.05]), ('거의 그대로', d[d.dx.abs() <= .05]), ('0.05 넘게 높아짐', d[d.dx > .05])): print(lab, len(q), 'dx', round(q.dx.median(), 3), 'dy', round(q.dy.median(), 4), '나아진 짝', int((q.dy < 0).sum()))
    print(d.sort_values('dx')[['stream', 'no', 'names', 'flow', 'x0', 'x1', 'gap0', 'gap1', 'dy', 'up']].round(3).iloc[list(range(10)) + list(range(-6, 0))].to_string())
    (HERE / 'data/within.json').write_text(json.dumps(out | {'pairs': d.round(4).values.tolist(), 'cols': list(d)}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
