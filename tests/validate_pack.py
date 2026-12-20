"""Regression tests for the release pack. Pass the original ZIP to verify all atlases."""
import base64
import json
import math
from pathlib import Path
import re
import sys
import unittest
from zipfile import ZipFile

PACK = Path(__file__).resolve().parents[1] / '[MTR3] Tokyu 2020 Series'
ASSETS = PACK / 'assets'
BODY = ASSETS / 'mtr/tokyu_2020'
SCRIPTS = ASSETS / 'tokyu2020/scripts'
SOURCE = None

# Independent of the generator: verify the actual output, including car order.
COLORS = {'2020': '21A288', '3020': '47B2E6', '6020': 'F98847'}
EXPECTED = {
    'tokyu_2020_normal_10': 'H T D T T A T T D E',
    'tokyu_3020_normal_6': 'H T D T D E',
    'tokyu_3020_normal_8': 'H T D T T T D E',
    'tokyu_6020_normal_5': 'H A T D E',
    'tokyu_6020_normal_7': 'H T D T T D E',
    'tokyu_6020_normal_7_q1': 'H T Q1 T T D E',
    'tokyu_6020_normal_7_q2': 'H T Q2 T T D E',
    'tokyu_6020_mini_4_q1': 'H Q1 T E',
}
for series in COLORS:
    EXPECTED[f'tokyu_{series}_mini_6'] = 'H A T T B E'
    EXPECTED[f'tokyu_{series}_mini_4'] = 'H A B E'
    for length in ('normal', 'mini'):
        EXPECTED[f'tokyu_{series}_{length}_flex'] = ''


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def resource(id_):
    return ASSETS / id_.replace(':', '/')


def strength(filters, car, total):
    # MTR3 DynamicTrainModel.matchesFilter: exact car beats %1; ties render.
    result = 0
    for token in filters.split(','):
        if token == '%1':
            result = 2
        elif token and int(token) in (car, car-total-1):
            return 3
    return result


def active(parts, car, total):
    return [p for p in parts if strength(p['whitelisted_cars'], car, total) >=
            strength(p['blacklisted_cars'], car, total)]


def geometry(filename):
    js = (SCRIPTS / filename).read_text(encoding='utf-8')
    return {k: json.loads(v) for k, v in re.findall(r'TOKYU_(\w+)_HELPER = new DisplayHelper\((.*?)\);', js, re.S)}


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trains = load(ASSETS / 'mtr/mtr_custom_resources.json')['custom_trains']
        cls.model = load(BODY / 'tokyu_2020.bbmodel')
        cls.groups = {g['name']: g['children'] for g in cls.model['outliner']}
        cls.props = {key: load(resource(t['model_properties'])) for key, t in cls.trains.items()}

    def test_catalogue(self):
        self.assertEqual(load(PACK / 'pack.mcmeta')['pack']['pack_format'], 15)
        self.assertEqual(set(self.trains), set(EXPECTED))
        self.assertEqual(len(set(t['name'] for t in self.trains.values())), 20)
        self.assertEqual({p.stem for p in (BODY/'formations').glob('*.json')}, set(EXPECTED))
        for old in ('properties_3020_8car.json', 'properties_3020_mini_8car.json'):
            self.assertFalse((BODY/old).exists())
        for key, t in self.trains.items():
            series, mini = key.split('_')[1], '_mini_' in key
            self.assertEqual(t['color'], COLORS[series])
            self.assertEqual(t['texture_id'], f'mtr:tokyu_2020/tokyu_{series}')
            self.assertTrue(resource(t['texture_id']+'.png').is_file())
            self.assertEqual(resource(t['model']), BODY/'tokyu_2020.bbmodel')
            self.assertEqual(resource(t['model_properties']), BODY/'formations'/(key+'.json'))
            self.assertEqual(t['base_train_type'], 'k_train_mini' if mini else 'k_train_small')
            self.assertEqual([self.props[key][k] for k in ('length','width','door_max')], [9 if mini else 19,2,11])
            script = key+'.js' if 'Q1' in EXPECTED[key] else ('led_mini.js' if mini else 'led.js')
            self.assertEqual(t['script_files'], ['tokyu2020:scripts/'+script])
            self.assertTrue((SCRIPTS/script).is_file())
            for p in self.props[key]['parts']:
                self.assertIn(p['name'], self.groups)
                self.assertNotIn('display', p)
                self.assertTrue(p['positions'])

    def test_shared_model(self):
        self.assertEqual(self.model['meta']['format_version'], '4.10')
        self.assertEqual(len(self.groups), 38)
        self.assertTrue(all(self.groups.values()))
        cubes = self.model['elements']
        self.assertEqual(len(cubes), 598)
        self.assertCountEqual([uid for group in self.groups.values() for uid in group], [e['uuid'] for e in cubes])
        for e in cubes:
            self.assertEqual(e['shade'], not e.get('mirror_uv', False))
            self.assertTrue(e['visibility'])
        self.assertEqual(base64.b64decode(self.model['textures'][0]['source'].split(',')[1]),
                         (BODY/'tokyu_6020.png').read_bytes())

    def check_car(self, key, car, total, role):
        mini, qseat = '_mini_' in key, role in ('Q1', 'Q2')
        parts = active(self.props[key]['parts'], car, total)
        def positions(name):
            return sorted((z,p['mirror']) for p in parts if p['name']==name for _,z in p['positions'])
        limit, pole = (64,52) if mini else (144,120)
        double = [(-pole,False),(pole,True)]
        self.assertEqual(positions('pantograph'), {'A':double[:1], 'B':double[1:], 'D':double,
                                                 'Q1':double, 'Q2':double}.get(role, []))
        self.assertEqual(positions('aircon'), [(0,car!=total)])
        cabs = ([(-limit,True)] if car==1 else []) + ([(limit,False)] if car==total else [])
        ends = ([(-limit,False)] if car!=1 else []) + ([(limit,True)] if car!=total else [])
        for family in ('exterior','interior','handrail'):
            suffix = '_qseat' if qseat and family=='exterior' else ''
            self.assertEqual(positions('end_'+family+suffix), ends)
            self.assertEqual(positions('head_'+family), cabs)
        self.assertEqual(positions('end_light'), ends)
        for name in ('front_display','run_number_display','headlights','tail_lights'):
            self.assertEqual(positions(name), cabs)
        self.assertEqual(positions('side_display'), [(0,False),(0,True)])
        windows = [(z,b) for z in ((0,) if mini else (-80,0,80)) for b in (False,True)]
        doors = [(z,b) for z in ((-40,40) if mini else (-120,-40,40,120)) for b in (False,True)]
        suffix = '_qseat' if qseat else ''
        self.assertEqual(positions('window_exterior'+suffix), windows)
        self.assertEqual(positions('door_exterior'+suffix), doors)
        for side in ('left','right'):
            for surface in ('exterior'+suffix,'interior'):
                self.assertEqual(positions('door_'+side+'_'+surface), doors)
        self.assertEqual(sum(len(p['positions']) for p in parts if p['door_offset']!='NONE'),4*len(doors))
        for p in parts:
            name = p['name']
            if name in ('headlights','tail_lights'):
                forward = (name=='headlights') == p['mirror']
                self.assertEqual(p['render_condition'], 'MOVING_FORWARDS' if forward else 'MOVING_BACKWARDS')
            if name=='doorlight_on':
                self.assertEqual((p['stage'],p['render_condition']),('LIGHTS','DOORS_OPEN'))
            if p['door_offset']!='NONE':
                self.assertEqual(p['door_offset'], ('LEFT' if p['mirror'] else 'RIGHT') +
                                 ('_POSITIVE' if name.startswith('door_left_') else '_NEGATIVE'))
        self.assertEqual(positions('end_seat'), ends if qseat else [])
        self.assertEqual(positions('window_seat_longitudinal'), windows if role=='Q2' else [])
        self.assertFalse(positions('window_seat_transverse'))
        self.assertEqual(any('_qseat' in p['name'] for p in parts), qseat)

    def test_fixed_formations(self):
        for key, layout in EXPECTED.items():
            roles = layout.split()
            for car, role in enumerate(roles,1):
                with self.subTest(train=key, car=car):
                    self.check_car(key, car, len(roles), role)

    def test_flexible_formations(self):
        for key, layout in EXPECTED.items():
            if layout:
                continue
            for total in range(1,17):
                with self.subTest(train=key, cars=total):
                    for car in range(1,total+1):
                        self.check_car(key, car, total, 'T')

    def test_qseat_switch(self):
        for key, text in EXPECTED.items():
            if 'Q1' not in text:
                continue
            js = (SCRIPTS/(key+'.js')).read_text(encoding='utf-8')
            q = json.loads(js.split('var TOKYU_Q1_CONFIG = ',1)[1].split(';',1)[0])
            self.assertEqual(q['car'], text.split().index('Q1'))
            self.assertEqual(q['texture'], self.trains[key]['texture_id']+'.png')
            offsets = (0,) if '_mini_' in key else (-80,0,80)
            for mode, flips in [('AT_DEPOT',[False,True]),('ON_ROUTE_FORWARDS',[True]),('ON_ROUTE_BACKWARDS',[False])]:
                name = 'window_seat_' + ('longitudinal' if mode=='AT_DEPOT' else 'transverse')
                self.assertCountEqual(q['layouts'][mode], [[name,b,z] for b in flips for z in offsets])
        for name, faces in load(SCRIPTS/'qseat.json')['meshes'].items():
            self.assertEqual(len(faces),len(self.groups[name])*6)
            for k in range(0,len(faces),6):
                cube = faces[k:k+6]
                center = [sum(sum(f[j:12:3]) for f in cube)/24 for j in range(3)]
                for f in cube:
                    self.assertAlmostEqual(math.hypot(*f[12:15]),1,places=6)
                    self.assertGreater(sum((f[j]-center[j])*f[12+j] for j in range(3)),0)

    def test_screen_normals(self):
        configs = geometry('led_geometry.js')
        self.assertEqual(set(configs),{'SIDE','HEAD','TAIL'})
        for name,cfg in configs.items():
            for slot in cfg['slots']:
                for vertices in slot['pos']:
                    a,b,c,d = vertices
                    self.assertGreater(a[1],b[1])
                    self.assertAlmostEqual(math.dist(a,b)*16*48,slot['texArea'][3],places=4)
                    self.assertAlmostEqual(math.dist(b,c)*16*48,slot['texArea'][2],places=4)
                    if name=='SIDE':
                        self.assertLess(a[0]*(c[2]-b[2]),0)
                    else:
                        sign = 1 if name=='HEAD' else -1
                        self.assertGreater(sign*a[2],9)
                        self.assertGreater(sign*(c[0]-b[0]),0)

    def test_mini_screens(self):
        normal, mini = geometry('led_geometry.js'), geometry('led_geometry_mini.js')
        self.assertEqual(normal['SIDE'], mini['SIDE'])
        for end,shift in [('HEAD',-5),('TAIL',5)]:
            for slot in normal[end]['slots']:
                for quad in slot['pos']:
                    for v in quad:
                        v[2] = round(v[2]+shift,8)
            self.assertEqual(normal[end], mini[end])

    def test_atlases_against_source(self):
        if not SOURCE:
            self.skipTest('pass the source ZIP to verify original textures')
        with ZipFile(SOURCE) as z:
            for series in COLORS:
                name = f'tokyu_{series}.png'
                self.assertTrue((BODY/name).read_bytes()==z.read('assets/mtr/'+name),name)


if __name__=='__main__':
    if len(sys.argv)>1 and not sys.argv[1].startswith('-'):
        SOURCE = sys.argv.pop(1)
    unittest.main()
