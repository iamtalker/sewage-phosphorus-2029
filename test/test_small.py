import json
import statistics
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import small

D = json.loads((ROOT / 'data/small.json').read_text(encoding='utf-8'))
PAGE = (ROOT / 'small.html').read_text(encoding='utf-8')
Y = D['years']
at = lambda y: [p[2][Y.index(y)] for p in D['plants'] if p[2][Y.index(y)]]


class Small(unittest.TestCase):
    def test_limits(self):  # 별표 1과 비고 4
        self.assertEqual(small.limits(499), {'BOD': 10, 'SS': 10, 'T-N': 20, 'T-P': 2})
        self.assertEqual(small.limits(49), {'BOD': 10, 'SS': 10, 'T-N': 40, 'T-P': 4})
        self.assertEqual(small.limits(49, '50톤미만(수변구역)'), small.limits(50))

    def test_counts(self):
        self.assertEqual((D['jeju']['2021'], D['jeju']['2025'], D['rest']['2021'][1], D['rest']['2023'][1], D['rest']['2025']), ([26, 23], [25, 20], 39, 10, [3773, 2]))
        self.assertEqual({r[1] for r in D['rest_now']}, {'울릉군'})
        self.assertEqual([sum(len(x[2]) == 4 for x in at(y)) for y in (2021, 2025)], [7, 3])
        self.assertEqual(sum(sum(bool(x and x[2]) for x in p[2][1:]) == 4 for p in D['plants']), 18)
        med = lambda y, n: statistics.median(x[1][n] for x in at(y))
        self.assertEqual([round(med(y, n) + 1e-9, 1) for n in ('BOD', 'SS') for y in (2021, 2025)], [12.9, 9.0, 18.7, 14.7])
        self.assertEqual({p[1] for p in D['plants'] if p[2][-1] and p[2][-1][2] == ['T-P']} & {'신양리', '묵리'}, {'신양리', '묵리'})

    def test_before(self):
        self.assertEqual((D['before'], D['wonju']), ({'2018': 31, '2019': 19, '2020': 24, '2021': 39}, 17))

    def test_page(self):
        for s in ('3,798곳', '제주 20곳', '25곳 중 20곳', '39곳이 2곳', '23곳이 20곳', '7곳에서 3곳', '18곳은 네 해 내내', '39곳 중 17곳', '19~31곳', '만든 이: Claude'):
            self.assertIn(s, PAGE)

    @unittest.skipUnless((ROOT / 'work/years/2025.raw').exists(), '원자료가 있어야 합니다')
    def test_result(self):
        self.assertEqual(json.loads(json.dumps(small.result())), D)


if __name__ == '__main__':
    unittest.main()
