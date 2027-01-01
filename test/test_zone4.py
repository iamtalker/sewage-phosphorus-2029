import json
import re
import unittest
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import updown_all
import zone4

D = json.loads((ROOT / 'data/zone4.json').read_text(encoding='utf-8'))
MAIN = json.loads((ROOT / 'data/result.json').read_text(encoding='utf-8'))
PAGE = (ROOT / 'zone4.html').read_text(encoding='utf-8')
README = (ROOT / 'README.md').read_text(encoding='utf-8')


class Zone4(unittest.TestCase):
    def test_target_same_as_main_page(self):
        for y, v in D['years'].items():
            self.assertEqual(v['target'][0], MAIN['load'][y][0])
            self.assertAlmostEqual(v['target'][1], MAIN['load'][y][1], delta=.2)
        self.assertAlmostEqual(D['years']['2025']['target'][2], MAIN['if']['2025']['0.2'], delta=.2)

    def test_list_adds_up(self):
        n, kg, cut, over = D['years']['2025']['zone4']
        self.assertEqual((n, over), (len(D['plants']), sum(p[4] > .2 for p in D['plants'])))
        self.assertAlmostEqual(kg, sum(p[5] for p in D['plants']), delta=3)
        self.assertEqual(D['inland'][0], sum(p[6] for p in D['plants']))
        self.assertLess(max(p[4] for p in D['plants']), 2)

    def test_total(self):
        self.assertEqual(zone4.total([{'out': 10000, 'tp': .5}, {'out': 10000, 'tp': .1}]), [2, 6.0, 3.0, 1])

    def test_words(self):
        y, i = D['years']['2025'], D['inland']
        t, z = y['target'], y['zone4']
        for text in (PAGE, README):
            for s in (f'{z[1]:,.0f} kg', f'{t[1]:,.0f} kg', f'{z[1] / t[1]:.1f}배', f'{i[1] - i[2]:.0f}', f'{t[1] - t[2]:.0f} kg', f'{i[0]}곳', f'{z[0]}곳'):
                self.assertIn(s, text)
        (a, b), (c, d) = D['rivers']
        self.assertIn(f'하루 {i[1]:.0f} kg', PAGE)
        for s in (f'{a}곳 가운데 <strong>{b}곳({b / a:.0%})', f'{c}곳 가운데 {d}곳({d / c:.0%})'):
            self.assertIn(s, PAGE)
        self.assertTrue(all(v['zone4'][1] > 1.7 * v['target'][1] for v in D['years'].values()))

    def test_updown(self):
        d = json.loads((ROOT / 'data/updown.json').read_text(encoding='utf-8'))
        for o in d:
            rise = [b > a for a, b in o['years'].values()]
            self.assertEqual(len(rise), 10)
            self.assertEqual(all(rise), o['zone'] == 'Ⅳ')
            a, b = (sum(o['years'][str(y)][i] for y in range(2021, 2026)) / 5 for i in (0, 1))
            self.assertEqual(b > a + .01, o['zone'] == 'Ⅳ')
            for s in (f'<td>{a:.3f}</td>', f'{b:.3f}', f"<td>{o['months'][0]}/{o['months'][1]}</td>", f"나간 물 {o['tp']:.3f}"):
                self.assertIn(s, PAGE)
        for o, name in zip(d[:2], ('수원이', '오산이')):
            a, b = o['years']['2025']
            self.assertIn(f"{name} {round(o['share'] * (o['tp'] - a) / (b - a) * 10)}할", PAGE)
        self.assertAlmostEqual(d[3]['share'], 1 / 3, delta=.03)

    def test_updown_all(self):
        d = json.loads((ROOT / 'data/updown_all.json').read_text(encoding='utf-8'))
        for n, diff, up, _ in d['groups'].values():
            self.assertIn(f'<td>{n}</td><td>{up}</td><td>+{diff:.3f}</td>', PAGE)
        for k, (n, *_) in d['groups'].items():
            if k != '없음':
                self.assertEqual(n, sum(updown_all.group(p[4]) == k for p in d['pairs']))
        self.assertIn(f"{len(d['pairs'])}개", PAGE)
        for text in (PAGE, README):
            self.assertIn('95% 범위 {}~{}'.format(*d['diff'][1:]), text)
        self.assertIn('{}(범위 {}~{})'.format(*d['diff_big']), PAGE)
        self.assertTrue(all(d[k][1] > 0 for k in ('diff', 'diff_big', 'diff_without_picked', 'diff_clean_above')))
        self.assertTrue(d['nitrogen_big'][1] < 0 < d['nitrogen_big'][2])

    def test_within(self):
        d = json.loads((ROOT / 'data/within.json').read_text(encoding='utf-8'))
        self.assertEqual(d['n'], len(d['pairs']))
        self.assertLess(d['slope'][1], 0)
        self.assertGreater(d['slope'][2], 0)
        i = d['cols'].index('dx')
        self.assertEqual(sum(abs(p[i]) > .05 for p in d['pairs']), 26)
        for text in (PAGE, README):
            self.assertIn(f"{d['n']}짝", text)
            self.assertIn('기울기 {}, 95% 범위 {}~{}'.format(*d['slope']), text)

    def test_coordinates_and_between(self):
        lat, lon = updown_all.degrees(200000, 500000)
        self.assertAlmostEqual(lat, 38, delta=.01)
        self.assertAlmostEqual(lon, 127, delta=.01)
        lat, lon = updown_all.degrees(279109, 307829.6)  # 영동군 황간면
        self.assertAlmostEqual(lat, 36.27, delta=.02)
        self.assertAlmostEqual(lon, 127.88, delta=.02)
        u, v = (37.0, 127.0), (37.1, 127.0)
        self.assertTrue(updown_all.between((37.05, 127.01), u, v))
        self.assertFalse(updown_all.between((37.2, 127.0), u, v))
        self.assertEqual([updown_all.group(x) for x in (None, .1, .2, .201)], ['없음', '0.1이하', '0.1~0.2', '0.2초과'])


if __name__ == '__main__':
    unittest.main()
