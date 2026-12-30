import json
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import smart

D = json.loads((ROOT / 'data/smart.json').read_text(encoding='utf-8'))
PAGE = (ROOT / 'smart.html').read_text(encoding='utf-8')
S = {s[2]: s for s in D['sites']}


class Rules(unittest.TestCase):
    def test_known_effect(self):  # 아무 변화가 없는 자료에 20% 줄어든 곳을 심으면 20%가 나와야 한다
        by = {}
        for y in smart.BEFORE + smart.AFTER:
            by[y] = {('x', '', str(i)): {'cap': 1000 + i, 'q': 700, 'bod': 150, 'how': '', 'u': 1 + i / 1000} for i in range(100)}
            for i, k in enumerate(smart.SITES):
                by[y][k] = {'cap': 1000 + i, 'q': 700, 'bod': 150, 'how': '', 'u': (.8 if y >= 2024 else 1)}
        r = smart.test(by, tries=200)[0]
        self.assertEqual((r['n'], r['diff'], r['p']), (17, -20.0, 0))


class Text(unittest.TestCase):
    def test_main(self):
        self.assertEqual((len(D['sites']), D['main']['n'], D['main']['diff']), (17, 15, -3.6))
        self.assertEqual([round(x) for x in D['main']['range']], [-16, 11])
        self.assertGreater(D['main']['p'], .25)
        v = [x for k, x in D['checks'].items() if not k.startswith('사업 전')]
        self.assertEqual((round(max(x['diff'] for x in v)), round(min(x['diff'] for x in v))), (-2, -6))
        self.assertTrue(all(x['p'] > .05 and x['range'][0] < 0 < x['range'][1] for x in (*v, D['all'], D['tn'], D['tp'])))
        self.assertEqual(D['far'], [3, 15, 39, 597])
        self.assertEqual((round(D['tn']['diff']), D['tp']['n']), (-7, 7))

    def test_doubt(self):
        d = D['doubt']
        self.assertEqual([d[k][:2] for k in ('뽑힌 해 앞 두 해', '앞선 흐름까지', '물이 바뀐 몫을 뺌')], [[17, -4.1], [15, -3.7], [15, -8.2]])
        self.assertEqual((round(d['물이 바뀐 몫을 뺌'][2], 2), d['water']['정동진'], round(100 * d['three'])), (.08, 32, 7))

    def test_three(self):
        self.assertEqual(sorted((s[6], s[2]) for s in D['sites'] if s[6] is not None)[:3], [(-41, '의성'), (-40, '가조'), (-34, '안심')])
        self.assertEqual((S['의성'][7], S['가조'][7]), ([0, 12], [3, 30]))
        self.assertEqual([S['안심'][4][-1], S['의성'][4][-1], S['가조'][4][-1]], [.361, .717, .598])

    @unittest.skipUnless((ROOT / 'work/years/2025.raw').exists(), '원자료가 있어야 합니다')
    def test_result(self):
        self.assertEqual(json.loads(json.dumps(smart.result())), D)
        a, b = smart.read(2021), smart.read(2025)
        cut = lambda k: round(100 - 100 * (b[k]['toe'] / b[k]['q']) / (a[k]['toe'] / a[k]['q']))
        self.assertEqual((cut(('경북', '의성군', '의성')), cut(('경남', '거창군', '가조'))), (27, 16))


if __name__ == '__main__':
    unittest.main()
