import json
import statistics
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import build

D = json.loads((ROOT / 'data/result.json').read_text(encoding='utf-8'))
PAGE = (ROOT / 'index.html').read_text(encoding='utf-8')
README = (ROOT / 'README.md').read_text(encoding='utf-8')
NOW = [p[6][-1] for p in D['plants']]


class Rules(unittest.TestCase):
    def test_load(self):
        ds = [{'out': 1000, 'tp': .3}, {'out': 2000, 'tp': .1}]
        self.assertAlmostEqual(build.load(ds), .5)
        self.assertAlmostEqual(build.load(ds, .2), .4)

    def test_key(self):
        self.assertEqual(build.key({'sido': '강원도', 'gu': '원주시', 'name': '원주 공공하수처리시설'}), ('강원', '원주시', '원주'))


class Text(unittest.TestCase):
    def test_announced(self):  # 정부 발표와 같은지
        self.assertEqual((D['load']['2024'][0], round(D['load']['2024'][1]), round(D['if']['2024']['0.052'])), (117, 1783, 576))
        self.assertEqual(round(100 * D['share']['2024']), 96)
        self.assertEqual(D['zone1'], [87, .0523])

    def test_counts(self):
        self.assertEqual((len(NOW), sum(x > .2 for x in NOW), sum(.1 < x <= .2 for x in NOW)), (117, 3, 36))
        self.assertEqual([(p[2], p[6][-1]) for p in D['plants'][:3]], [('중랑물재생센터', .321), ('서남', .288), ('금촌 증설', .211)])
        self.assertEqual(sum(None in p[6] for p in D["plants"]), 4)
        self.assertEqual(NOW, sorted(NOW, reverse=True))

    def test_loads(self):
        for y in ('2024', '2025'):
            for v in (D['load'][y][1], *D['if'][y].values()):
                self.assertIn(f'{v:,.0f} kg', README)
        self.assertEqual([round(D['load'][y][2]) for y in ('2020', '2021', '2023', '2024', '2025')], [649, 628, 557, 717, 835])
        self.assertIn('2020년 649, 2021년 628, 2023년 557, 2024년 717, 2025년 835 kg', PAGE)
        self.assertEqual(round(100 * D['load']['2025'][2] / D['load']['2025'][1]), 44)
        a, c = D['load']['2024'][1], D['if']['2024']
        self.assertEqual((round(100 - 100 * c['0.2'] / a), round(100 - 100 * c['0.1'] / a), round(100 - 100 * c['0.052'] / a)), (12, 43, 68))

    def test_days(self):
        v = D['daily'].values()
        low = [x[2] for x in v if x[0] <= .1]
        mid = [x[2] for x in v if .1 < x[0] <= .2]
        self.assertEqual((len(low), max(low), len(mid), min(mid), max(mid)), (8, 5, 16, 7, 166))
        self.assertLess(max(x[0] for x in v), .4)  # 그림의 가로 끝
        self.assertEqual([D['2026'][k][0] for k in ('서남 전체', '중랑 제1처리장', '중랑 제3처리장')], [.223, .233, .311])
        self.assertEqual(sum(x <= .1 for x in NOW), 78)

    def test_page(self):
        for s in ('117곳 중 114곳', '12%', '43%', '68%', '1,917 kg', '835 kg', '<strong>36곳</strong>', '166일', '78곳', '만든 이: Claude', '24시간 평균값이 한 번이라도', '1차 300만 원, 2차 400만 원, 3차부터 500만 원'):
            self.assertIn(s, PAGE)


@unittest.skipUnless((ROOT / 'work/years/2025.raw').exists(), '원자료가 있어야 합니다')
class Raw(unittest.TestCase):
    def test_same_file(self):
        f = lambda y: (ROOT / f'work/years/{y}.raw').read_bytes()
        self.assertEqual(f(2021), f(2022))

    def test_rounded(self):  # 2019년 파일만 소수 한 자리로 반올림되어 있다
        r = lambda y: [round(d['tp'], 1) == d['tp'] for d in build.target(y)]
        self.assertTrue(all(r(2019)))
        self.assertTrue(all(sum(r(y)) < 5 for y in build.YEARS))

    def test_seoul(self):  # 서울시가 따로 낸 하루 값의 평균과 공단 연평균
        s = build.seoul()
        for y in build.YEARS:
            tp = next(d['tp'] for d in build.target(y) if build.key(d)[2] == '서남')
            self.assertAlmostEqual(statistics.mean(s['서남', '전체', y]), tp, delta=.0006)

    def test_result(self):
        self.assertEqual(json.loads(json.dumps(build.result())), D)


if __name__ == '__main__':
    unittest.main()
