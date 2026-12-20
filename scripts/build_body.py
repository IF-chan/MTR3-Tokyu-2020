"""Build normal and mini 3020 prototypes from NonPlayerCharacter's MTR4 ZIP (read only)."""
import base64
from collections import defaultdict
from io import BytesIO
import json
import math
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / '[MTR3] Tokyu 2020 Series'
MTR = PACK / 'assets/mtr'
BODY = MTR / 'tokyu_2020'
SCRIPTS = PACK / 'assets/tokyu2020/scripts'
LAYOUT = ('H', 'A', 'T', 'Q1', 'Q2', 'B', 'D', 'E')
MINI_LAYOUT = ('H', 'A', 'T', 'Q1', 'Q2', 'T', 'B', 'E')
ROLES = {
    'H': '3020_series_cab_forwards', 'E': '3020_series_cab_backwards',
    'T': '3020_series_trailer', 'D': '3020_series_pantograph_trailer',
    'A': '3020_series_pantograph_trailer', 'B': '3020_series_pantograph_trailer',
    'Q1': '6020_series_q_seat_trailer_1', 'Q2': '6020_series_q_seat_trailer_2',
}
CONDITIONS = {'NORMAL': 'ALL', 'ON_ROUTE_FORWARDS': 'MOVING_FORWARDS',
              'ON_ROUTE_BACKWARDS': 'MOVING_BACKWARDS', 'DOORS_OPENED': 'DOORS_OPEN'}
SCREENS = ('side_display', 'front_display', 'run_number_display')


def emit(path, obj, compact=False):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=None if compact else 2,
                               separators=(',', ':') if compact else None) + '\n', encoding='utf-8')


def convert_model(archive, model):
    # BB5 stores group metadata separately from the tree. These groups are flat.
    groups = {g['uuid']: g for g in model.pop('groups')}
    cubes = {e['uuid']: e for e in model['elements']}
    by_name = {}
    for node in model['outliner']:
        group = groups[node['uuid']]
        if any(group.get('rotation', [])):
            raise ValueError('Unexpected group transform: ' + group['name'])
        # BB5 metadata also contains an empty children placeholder.
        node.update(group, children=node['children'], visibility=True)
        by_name[group['name']] = [cubes[uid] for uid in node['children']]
    for e in cubes.values():
        e['visibility'] = True
        e['shade'] = not e.get('mirror_uv', False)  # MTR3 mirror flag
        e.setdefault('uv_offset', [0, 0])
    model['meta']['format_version'] = '4.10'
    model['name'] = 'Tokyu 3020 / Q-Seat (MTR3)'
    for k in ('reference_images', 'timeline_setups', 'unhandled_root_fields'):
        model.pop(k, None)

    # MTR3 uses one atlas per train. Only fill Q-Seat UVs, never replace the
    # blue 3020 livery or paint over any existing nontransparent pixel.
    def image(series):
        return Image.open(BytesIO(archive.read(f'assets/mtr/tokyu_{series}.png'))).convert('RGBA')
    atlas, donor = image(3020), image(6020)
    w, h = model['resolution']['width'], model['resolution']['height']
    scale = atlas.width // w
    if atlas.size != donor.size or atlas.size != (w * scale, h * scale):
        raise ValueError('Unexpected atlas size')
    for name, elements in by_name.items():
        if 'seat' not in name:
            continue
        for e in elements:
            for face in e['faces'].values():
                a, b, c, d = (round(n * scale) for n in face['uv'])
                if a == c or b == d:
                    continue
                box = (min(a,c), min(b,d), max(a,c), max(b,d))
                old, new = atlas.crop(box), donor.crop(box)
                if old.tobytes() == new.tobytes():
                    continue
                if old.getbbox():
                    raise ValueError(f'Unexpected shared livery UV: {name} {box}')
                atlas.paste(new, box)
    data = BytesIO()
    atlas.save(data, 'PNG')
    png = data.getvalue()
    (BODY / 'tokyu_3020.png').write_bytes(png)
    texture = next(t for t in model['textures'] if t['name'] == 'tokyu_3020.png')
    texture.update(id='0', relative_path='tokyu_3020.png', visible=True, use_as_default=True,
                   source='data:image/png;base64,' + base64.b64encode(png).decode('ascii'))
    model['textures'] = [texture]
    emit(BODY / 'tokyu_2020.bbmodel', model, compact=True)
    return by_name


def mini_positions(name, points):
    # Remove one 80-unit bay from each end, preserving full-size doors and seats.
    # Apply before separating native parts from ANTE's switchable Q1 rows.
    if name.startswith('window_'):
        return [q for q in points if q['z'] == 0]
    if name.startswith('door_'):
        return [q for q in points if abs(q['z']) == 40]
    if name == 'pantograph':
        # The centered 3020 A/C spans -33..33; leave space on both sides.
        return [dict(q, z=math.copysign(52, q['z'])) for q in points]
    return [dict(q, z=math.copysign(64, q['z'])) if abs(q['z']) == 144 else q for q in points]


def build_parts(load, vehicles, groups, layout, *, mini=False):
    parts, dynamic = [], defaultdict(list)
    for car, role in enumerate(layout, 1):
        info = vehicles[ROLES[role]]['models'][0]
        props = load(info['modelPropertiesResource'])
        defs = {d['name']: d for d in load(info['positionDefinitionsResource'])['positionDefinitions']}
        for p in props['parts']:
            for name in p['names']:
                if name not in groups:
                    raise ValueError('Missing group: ' + name)
                for flip, key in enumerate(('positions', 'positionsFlipped')):
                    points = [q for ref in p['positionDefinitions'] for q in defs[ref][key]]
                    if mini:
                        points = mini_positions(name, points)
                    if not points:
                        continue
                    if any(q['y'] or q['x'] for q in points):
                        raise ValueError('Expected centered instances: ' + name)
                    if name == 'pantograph' and role in ('A', 'B') and bool(flip) != (role == 'B'):
                        continue
                    # AT_DEPOT doesn't exist in MTR3. Keep all *switchable*
                    # seat rows in one ANTE layer so the two layouts never overlap.
                    if role == 'Q1' and name.startswith('window_seat_'):
                        dynamic[p['condition']].extend([name, bool(flip), q['z']] for q in points)
                        continue
                    mult = p['doorZMultiplier']
                    door = 'NONE' if not mult else ('LEFT' if flip else 'RIGHT') + (
                        '_POSITIVE' if mult > 0 else '_NEGATIVE')
                    parts.append(dict(name=name, mirror=bool(flip), door_offset=door,
                                      stage='LIGHTS' if p['renderStage'] == 'LIGHT' else p['renderStage'],
                                      skip_rendering_if_too_far=False, render_condition=CONDITIONS[p['condition']],
                                      positions=[[q['x'], q['z']] for q in points],
                                      whitelisted_cars=str(car), blacklisted_cars='%1'))
    filename = 'properties_3020_mini_8car.json' if mini else 'properties_3020_8car.json'
    emit(BODY / filename, dict(transport_mode='TRAIN', length=9 if mini else 19, width=2,
                               door_max=11, parts=parts))
    return parts, dynamic


def transform(e, point, flip=False, offset=0):
    # BB cube-local X/Y/Z rotations -> native renderer -> ANTE car coordinates.
    origin = e['origin']
    x, y, z = [v - o for v, o in zip(point, origin)]
    a, b, c = map(math.radians, e.get('rotation', [0, 0, 0]))
    y, z = y*math.cos(a)-z*math.sin(a), y*math.sin(a)+z*math.cos(a)
    x, z = x*math.cos(b)+z*math.sin(b), -x*math.sin(b)+z*math.cos(b)
    x, y = x*math.cos(c)-y*math.sin(c), x*math.sin(c)+y*math.cos(c)
    sign = 1 if flip else -1
    return [sign*(x+origin[0])/16, (y+origin[1])/16, (sign*(z+origin[2])-offset)/16]


def normal(points):
    a, b = [[v-u for v, u in zip(p, points[0])] for p in points[1:3]]
    n = [a[i-2]*b[i-1] - a[i-1]*b[i-2] for i in range(3)]
    size = math.hypot(*n)
    return [v/size for v in n]


# Box corners, indexed as xyz bits. Each face starts at its UV top-left,
# followed by bottom-left, bottom-right, top-right (outward winding).
FACES = {'north': (6, 4, 0, 2), 'south': (3, 1, 5, 7),
         'east': (7, 5, 4, 6), 'west': (2, 0, 1, 3),
         'up': (2, 3, 7, 6), 'down': (1, 0, 4, 5)}


def corners(e, face, flip=False, offset=0):
    for code in FACES[face]:
        point = [e['to' if code & (4 >> i) else 'from'][i] for i in range(3)]
        yield transform(e, point, flip, offset)


def build_seats(groups, dynamic, resolution):
    # Cache one bay of each layout. Repetition and 180-degree mirrors are
    # expanded once on resource load, not once per frame or train instance.
    meshes = {}
    for name in ('window_seat_transverse', 'window_seat_longitudinal'):
        faces = []
        for e in groups[name]:
            if e.get('mirror_uv') or e.get('inflate'):
                raise ValueError('Unsupported seat cube transform')
            for side, face in e['faces'].items():
                if face.get('rotation'):
                    raise ValueError('Unsupported seat UV rotation')
                pts = list(corners(e, side))
                u, v, U, V = [q / resolution[k] for q, k in zip(face['uv'], ('width','height')*2)]
                coords = [n for p in pts for n in p] + normal(pts) + [u, v, U, V]
                faces.append([round(n, 8) for n in coords])
        meshes[name] = faces
    emit(SCRIPTS / 'qseat.json', dict(car=LAYOUT.index('Q1'), meshes=meshes, layouts=dynamic), compact=True)


def build_led(groups, parts, layout, filename):
    def slot(name, car, x):
        e, = groups[name]
        quads = []
        for p in parts:
            if p['name'] != name or p['whitelisted_cars'] != str(car):
                continue
            for _, z in p['positions']:
                points = list(corners(e, 'north', p['mirror'], z))
                n = normal(points)
                quads.append([[round(q + 0.0015*d, 8) for q, d in zip(v, n)] for v in points])
        w, h = [round((e['to'][i] - e['from'][i])*48) for i in (0, 1)]
        return dict(name='number' if name == SCREENS[2] else 'destination', texArea=[x, 0, w, h],
                    offsets=[[0,0,0]], pos=quads)
    js = '// Generated from the 2020-series screen cubes, 48 pixels per model unit.\n'
    for label, car in [('SIDE', 1), ('HEAD', 1), ('TAIL', len(layout))]:
        slots = [slot(SCREENS[0 if label == 'SIDE' else 1], car, 0)]
        if label != 'SIDE':
            slots.append(slot(SCREENS[2], car, slots[0]['texArea'][2]))
        size = [sum(s['texArea'][2] for s in slots), max(s['texArea'][3] for s in slots)]
        cfg = dict(version=1, renderType='light', texSize=size, slots=slots)
        js += f'var TOKYU_{label}_HELPER = new DisplayHelper({json.dumps(cfg, indent=2)});\n'
    (SCRIPTS / filename).write_text(js, encoding='utf-8')


def main(source):
    with ZipFile(source, 'r') as archive:
        def load(id_):
            return json.loads(archive.read('assets/' + id_.replace(':', '/')))
        vehicles = {v['id'].removeprefix('tokyu_'): v for v in load('mtr:mtr_custom_resources.json')['vehicles']}
        cab = vehicles[ROLES['H']]
        model = load(cab['models'][0]['modelResource'])
        BODY.mkdir(parents=True, exist_ok=True)
        SCRIPTS.mkdir(parents=True, exist_ok=True)
        groups = convert_model(archive, model)
        parts, dynamic = build_parts(load, vehicles, groups, LAYOUT)
        build_seats(groups, dynamic, model['resolution'])
        build_led(groups, parts, LAYOUT, 'led_geometry.js')
        mini_parts, mini_rows = build_parts(load, vehicles, groups, MINI_LAYOUT, mini=True)
        build_led(groups, mini_parts, MINI_LAYOUT, 'led_geometry_mini.js')
        # Only the row placements differ; both variants use the same seat meshes.
        mini_spec = dict(car=MINI_LAYOUT.index('Q1'), layouts=mini_rows)
        (SCRIPTS / 'led_mini.js').write_text(
            '// Generated by scripts/build_body.py. Reuse the 3020 LED and seat renderer.\n'
            + 'var TOKYU_MINI = ' + json.dumps(mini_spec, indent=2) + ';\n'
            + 'include(Resources.id("tokyu2020:scripts/led.js"));\n', encoding='utf-8')
        train = dict(name='东急 3020 系 · 8 节验证车 (Q-Seat 1+2)', color=cab['color'],
                     description='Tokyu 3020 | Select 8 cars | H-A-T-Q1-Q2-B-D-E | NonPlayerCharacter | Requires ANTE',
                     base_train_type='k_train_small', wikipedia_article=cab['wikipediaArticle'].rstrip('#'),
                     model='mtr:tokyu_2020/tokyu_2020.bbmodel', texture_id='mtr:tokyu_2020/tokyu_3020',
                     model_properties='mtr:tokyu_2020/properties_3020_8car.json',
                     gangway_connection_id='mtr:textures/entity/sp1900', train_barrier_id='',
                     door_animation_type='STANDARD', render_door_overlay=False, rider_offset=0,
                     speed_sound_base_id=cab['legacySpeedSoundBaseResource'], speed_sound_count=cab['legacySpeedSoundCount'],
                     door_sound_base_id=cab['legacyDoorSoundBaseResource'], door_close_sound_time=cab['legacyDoorCloseSoundTime'],
                     accel_sound_at_coast=False, const_playback_speed=False, script_files=['tokyu2020:scripts/led.js'])
        mini_train = dict(train, name='东急 3020 系 · 迷你 8 节验证车 (Q-Seat 1+2)',
                          description='Tokyu 3020 Mini | Select 8 cars | H-A-T-Q1-Q2-T-B-E | NonPlayerCharacter | Requires ANTE',
                          base_train_type='k_train_mini', model_properties='mtr:tokyu_2020/properties_3020_mini_8car.json',
                          script_files=['tokyu2020:scripts/led_mini.js'])
        emit(MTR / 'mtr_custom_resources.json', {'custom_trains': {
            'tokyu_3020_8car_test': train, 'tokyu_3020_mini_8car_test': mini_train}})
        (PACK / 'pack.png').write_bytes(archive.read('pack.png'))
        emit(PACK / 'pack.mcmeta', {'pack': {'pack_format': 15, 'description': 'Tokyu 2020 Series | 3020 8-car normal + mini | NonPlayerCharacter | MTR3 + ANTE'}})
        print(f'3020: {len(groups)} groups, {len(model["elements"])} cubes, {len(parts)} normal / {len(mini_parts)} mini rules, {len(mini_rows)} mini Q1 layouts')


if __name__ == '__main__':
    main(sys.argv[1])
