import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import power

D = json.loads((ROOT / 'data/power.json').read_text(encoding='utf-8'))
PAGE = (ROOT / 'power.html').read_text(encoding='utf-8')
RAW = (ROOT / 'work/years/2025.raw').exists()


def plant(u, kwh=None, q=100, bod=100):
    return {'cap': 1000, 'q': q * 5, 'u': u, 'kwh': kwh or u * q * 1825, 'toe': u, 'bod': bod, 'how': ''}


class Rules(unittest.TestCase):
    def test_clean(self):
        by = {1: {'a': plant(1), 'b': plant(1)}, 2: {'a': plant(5), 'b': plant(1)}, 3: {'a': plant(1.1), 'b': plant(1.2)}}
        ok, why = power.clean(by)
        self.assertEqual({y: sorted(v) for y, v in ok.items()}, {1: ['a', 'b'], 2: [], 3: ['a', 'b']})
        self.assertEqual(why, {(2, '튐'): 1, (2, '같음'): 1})

    def test_changed(self):  # 앞 네 해 중 한 해라도 지금만큼 낮았으면 줄인 곳으로 세지 않는다
        old = {y: {'a': plant(1), 'b': plant(.6 if y == 2018 else 1)} for y in (2018, 2019, 2020, 2021)}
        new = {y: {'a': plant(.6), 'b': plant(.6)} for y in (2024, 2025)}
        self.assertEqual(power.changed(old, new), (['a'], 2))
        self.assertEqual(power.changed(old, new, False), ([], 2))


class Text(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual((len(D['plants']), D['spread']['0.1'], D['spread']['0.9'], D['link']['2021-2025'][0]), (716, .6, 1.54, .76))
        self.assertEqual((D['changed'], len(D['down'])), ([616, 7, 12], 7))
        self.assertEqual(sum(p[10] > 1.5 for p in D['plants']), 91)
        self.assertTrue(all(x[2] < 5 for p in D['down'] for x in p[4][-2:]))
        self.assertEqual({p[2] for p in D['down']} >= {'계룡', '의성', '안심'}, True)
        for s in ('716곳', '0.60', '1.54', '0.76', '616곳', '91곳', '만든 이: Claude'):
            self.assertIn(s, PAGE)

    def test_peers(self):
        for i, p in enumerate(D['plants']):
            self.assertEqual((len(set(p[11])), i in p[11]), (20, False))

    @unittest.skipUnless(RAW, '원자료가 있어야 합니다')
    def test_result(self):
        self.assertEqual(json.loads(json.dumps(power.result())), D)

    @unittest.skipUnless(RAW, '원자료가 있어야 합니다')
    def test_own_energy(self):  # 총에너지는 전력에 자체에너지를 더한 값이다
        rows = [x for x in power.read(2025).values() if x['kwh'] and x['own'] > .02 * x['toe']]
        self.assertGreater(len(rows), 200)
        self.assertTrue(all(abs(x['kwh'] * power.TOE + x['own'] - x['toe']) < .03 * x['toe'] for x in rows))


if __name__ == '__main__':
    unittest.main()
