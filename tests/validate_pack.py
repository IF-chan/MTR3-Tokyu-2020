"""Run with the original ZIP to include the source/atlas comparison."""
import base64
from io import BytesIO
import json
import math
from pathlib import Path
import re
import sys
import unittest
from zipfile import ZipFile

from PIL import Image

PACK = Path(__file__).resolve().parents[1] / '[MTR3] Tokyu 2020 Series'
ASSETS = PACK / 'assets'
SCRIPTS = ASSETS / 'tokyu2020/scripts'
SOURCE = None


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def resource(id_):
    return ASSETS / id_.replace(':', '/')


class Prototype(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trains = load(ASSETS / 'mtr/mtr_custom_resources.json')['custom_trains']
        cls.train = cls.trains['tokyu_3020_8car_test']
        cls.model = load(resource(cls.train['model']))
        cls.texture = resource(cls.train['texture_id'] + '.png')
        cls.groups = {g['name']: g['children'] for g in cls.model['outliner']}
        cls.props = load(resource(cls.train['model_properties']))
        cls.cars = {i: [p for p in cls.props['parts'] if p['whitelisted_cars'] == str(i)] for i in range(1,9)}

    def positions(self, car, name):
        return sorted((z, p['mirror']) for p in self.cars[car] if p['name'] == name for _, z in p['positions'])

    def test_registration_and_model(self):
        self.assertEqual(load(PACK / 'pack.mcmeta')['pack']['pack_format'], 15)
        self.assertEqual(set(self.trains), {'tokyu_3020_8car_test', 'tokyu_3020_mini_8car_test'})
        self.assertEqual(self.train['color'], '47B2E6')
        self.assertEqual(self.train['script_files'], ['tokyu2020:scripts/led.js'])
        self.assertEqual([self.props[k] for k in ('length','width','door_max')], [19,2,11])
        self.assertEqual(self.model['meta']['format_version'], '4.10')
        self.assertEqual(len(self.groups), 38)
        self.assertTrue(all(self.groups.values()))
        cubes = self.model['elements']
        self.assertEqual(len(cubes), 598)
        self.assertCountEqual([uid for group in self.groups.values() for uid in group], [e['uuid'] for e in cubes])
        for e in cubes:
            self.assertEqual(e['shade'], not e.get('mirror_uv', False))
            self.assertTrue(e['visibility'])
        for p in self.props['parts']:
            self.assertIn(p['name'], self.groups)
            self.assertEqual(p['blacklisted_cars'], '%1')
            self.assertIn(int(p['whitelisted_cars']), self.cars)
            self.assertNotIn('display', p)
        self.assertEqual(base64.b64decode(self.model['textures'][0]['source'].split(',')[1]), self.texture.read_bytes())

    def test_car_ends_pantographs_and_lights(self):
        double = [(-120,False),(120,True)]
        expected = [[], double[:1], [], double, double, double[1:], double, []]
        for i, parts in self.cars.items():
            self.assertEqual(self.positions(i,'pantograph'), expected[i-1], i)
            self.assertEqual(len(self.positions(i,'aircon')), 1)
            for family in ('exterior','interior','handrail'):
                suffix = '_qseat' if family == 'exterior' and i in (4,5) else ''
                ends = self.positions(i,'end_'+family+suffix)
                cabs = self.positions(i,'head_'+family)
                self.assertEqual(cabs, {1:[(-144,True)],8:[(144,False)]}.get(i, []))
                self.assertEqual(sorted(z for z,_ in ends+cabs), [-144,144])
            self.assertEqual(self.positions(i,'side_display'), [(0,False),(0,True)])
            for name in ('front_display','run_number_display'):
                self.assertEqual(self.positions(i,name),self.positions(i,'head_exterior'))
            for p in parts:
                if p['name'] in ('headlights','tail_lights'):
                    forward = (p['name']=='headlights') == (i==1)
                    self.assertEqual(p['render_condition'], 'MOVING_FORWARDS' if forward else 'MOVING_BACKWARDS')
                if p['name']=='doorlight_on':
                    self.assertEqual((p['stage'],p['render_condition']),('LIGHTS','DOORS_OPEN'))

    def test_doors_and_windows(self):
        for i, parts in self.cars.items():
            suffix = '_qseat' if i in (4,5) else ''
            self.assertEqual(self.positions(i,'window_exterior'+suffix), [(z,b) for z in (-80,0,80) for b in (False,True)])
            for side in ('left','right'):
                for surface in ('exterior'+suffix,'interior'):
                    name = 'door_'+side+'_'+surface
                    self.assertEqual(self.positions(i,name),[(z,b) for z in (-120,-40,40,120) for b in (False,True)])
                    for p in parts:
                        if p['name']==name:
                            self.assertEqual(p['door_offset'], ('LEFT' if p['mirror'] else 'RIGHT') + ('_POSITIVE' if side=='left' else '_NEGATIVE'))
            self.assertEqual(sum(len(p['positions']) for p in parts if p['door_offset']!='NONE'),32)

    def test_qseat_switch(self):
        q = load(SCRIPTS / 'qseat.json')
        self.assertEqual(q['car'], 3)
        for i in self.cars:
            self.assertEqual(len(self.positions(i,'end_seat')), 2 if i in (4,5) else 0)
            self.assertEqual(len(self.positions(i,'window_seat_longitudinal')), 6 if i==5 else 0)
            self.assertFalse(self.positions(i,'window_seat_transverse'))
        for mode, flips in [('AT_DEPOT',[False,True]),('ON_ROUTE_FORWARDS',[True]),('ON_ROUTE_BACKWARDS',[False])]:
            name = 'window_seat_' + ('longitudinal' if mode=='AT_DEPOT' else 'transverse')
            self.assertCountEqual(q['layouts'][mode], [[name,b,z] for b in flips for z in (-80,0,80)])
        for name, faces in q['meshes'].items():
            self.assertEqual(len(faces),len(self.groups[name])*6)
            for k in range(0,len(faces),6):
                cube = faces[k:k+6]
                center = [sum(sum(f[j:12:3]) for f in cube)/24 for j in range(3)]
                for f in cube:
                    self.assertAlmostEqual(math.hypot(*f[12:15]),1,places=6)
                    self.assertGreater(sum((f[j]-center[j])*f[12+j] for j in range(3)),0)

    def test_screen_normals(self):
        js = (SCRIPTS/'led_geometry.js').read_text(encoding='utf-8')
        configs = {k:json.loads(v) for k,v in re.findall(r'TOKYU_(\w+)_HELPER = new DisplayHelper\((.*?)\);',js,re.S)}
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

    def test_mini_layout(self):
        train = self.trains['tokyu_3020_mini_8car_test']
        self.assertEqual(train['base_train_type'], 'k_train_mini')
        self.assertEqual(train['script_files'], ['tokyu2020:scripts/led_mini.js'])
        for key in ('model','texture_id','color','door_animation_type'):
            self.assertEqual(train[key], self.train[key])
        props = load(resource(train['model_properties']))
        self.assertEqual([props[k] for k in ('length','width','door_max')], [9,2,11])
        # Compare each mini car to the corresponding validated normal role.
        # Car 6 is now a trailer, and car 7 inherits the single B pantograph.
        source_cars = [1,2,3,4,5,3,6,8]
        self.assertEqual(len(props['parts']),sum(len(self.cars[i]) for i in source_cars))
        for i, source in enumerate(source_cars,1):
            parts = [p for p in props['parts'] if p['whitelisted_cars']==str(i)]
            self.assertEqual(len(parts),len(self.cars[source]))
            for actual, original in zip(parts,self.cars[source]):
                positions = []
                for x,z in original['positions']:
                    if abs(z)==80 or (abs(z)==120 and original['name']!='pantograph'):
                        continue
                    z = {-144:-64,144:64,-120:-52,120:52}.get(z,z)
                    positions.append([x,z])
                self.assertTrue(positions)
                self.assertEqual(actual,dict(original,positions=positions,whitelisted_cars=str(i)),(i,actual['name']))

    def test_mini_qseat_and_screens(self):
        entry = (SCRIPTS/'led_mini.js').read_text(encoding='utf-8')
        placement = json.loads(entry.split('var TOKYU_MINI = ',1)[1].split(';',1)[0])
        self.assertEqual(placement['car'],3)
        standard = load(SCRIPTS/'qseat.json')['layouts']
        self.assertEqual(placement['layouts'],{k:[r for r in rows if r[2]==0] for k,rows in standard.items()})
        def geometry(filename):
            js = (SCRIPTS/filename).read_text(encoding='utf-8')
            return {k:json.loads(v) for k,v in re.findall(r'TOKYU_(\w+)_HELPER = new DisplayHelper\((.*?)\);',js,re.S)}
        normal, mini = geometry('led_geometry.js'), geometry('led_geometry_mini.js')
        self.assertEqual(normal['SIDE'], mini['SIDE'])
        for end,shift in [('HEAD',-5),('TAIL',5)]:
            for slot in normal[end]['slots']:
                for quad in slot['pos']:
                    for v in quad:
                        v[2] = round(v[2]+shift,8)
            self.assertEqual(normal[end], mini[end])

    def test_atlas_against_source(self):
        if not SOURCE:
            self.skipTest('pass the source ZIP to verify original pixels')
        with ZipFile(SOURCE) as z:
            def image(series):
                return Image.open(BytesIO(z.read('assets/mtr/tokyu_'+series+'.png'))).convert('RGBA')
            originals = [image('3020'),image('6020')]
        atlas = Image.open(self.texture).convert('RGBA')
        self.assertEqual(atlas.size,(2304,2304))
        cubes = {e['uuid']:e for e in self.model['elements']}
        for name,ids in self.groups.items():
            donor = originals[int('seat' in name)]
            for uid in ids:
                for face in cubes[uid]['faces'].values():
                    a,b,c,d = [round(v*4) for v in face['uv']]
                    if a==c or b==d: continue
                    box = min(a,c),min(b,d),max(a,c),max(b,d)
                    self.assertTrue(atlas.crop(box).tobytes()==donor.crop(box).tobytes(),(name,box))


if __name__=='__main__':
    if len(sys.argv)>1 and not sys.argv[1].startswith('-'):
        SOURCE = sys.argv.pop(1)
    unittest.main()
