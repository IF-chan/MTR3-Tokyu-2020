"""Build the Tokyu 2020/3020/6020 catalogue from NonPlayerCharacter's read-only MTR4 ZIP."""
import base64
from collections import defaultdict
import json
import math
from pathlib import Path
import sys
from zipfile import ZipFile

from formations import LINES, catalogue

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / '[MTR3] Tokyu 2020 Series'
MTR = PACK / 'assets/mtr'
BODY = MTR / 'tokyu_2020'
SCRIPTS = PACK / 'assets/tokyu2020/scripts'
FORMATIONS = BODY / 'formations'
ROLES = {
    'H': 'cab_forwards', 'E': 'cab_backwards', 'T': 'trailer',
    'A': 'pantograph_trailer', 'B': 'pantograph_trailer', 'D': 'pantograph_trailer',
    'Q1': 'q_seat_trailer_1', 'Q2': 'q_seat_trailer_2',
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
    model['name'] = 'Tokyu 2020 / 3020 / 6020 (MTR3)'
    for k in ('reference_images', 'timeline_setups', 'unhandled_root_fields'):
        model.pop(k, None)

    # Q-Seat is now exclusive to 6020. All three original atlases can be used
    # unchanged; the complete 6020 atlas also previews all groups in Blockbench.
    for series in LINES:
        filename = f'tokyu_{series}.png'
        (BODY / filename).write_bytes(archive.read('assets/mtr/' + filename))
    png = (BODY / 'tokyu_6020.png').read_bytes()
    texture = next(t for t in model['textures'] if t['name'] == 'tokyu_6020.png')
    texture.update(id='0', relative_path='tokyu_6020.png', visible=True, use_as_default=True,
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


def flex_filters(role, name, flip):
    # The trailer supplies the shared body exactly once, even in a single car.
    # Replace only the two outward gangways, not the inward ones.
    if role == 'T':
        if name.startswith('end_'):
            return '', '-1' if flip else '1'
        return '', '-1' if name == 'aircon' else ''
    if (name.startswith('head_') or name in ('headlights','tail_lights','front_display','run_number_display')
            or (role == 'E' and name == 'aircon')):
        return ('1' if role == 'H' else '-1'), '%1'
    return None


def build_parts(load, vehicles, groups, entry):
    parts, dynamic = [], defaultdict(list)
    for car, role in enumerate(entry.layout or ('H', 'T', 'E'), 1):
        info = vehicles[f'{entry.series}_series_{ROLES[role]}']['models'][0]
        props = load(info['modelPropertiesResource'])
        defs = {d['name']: d for d in load(info['positionDefinitionsResource'])['positionDefinitions']}
        for p in props['parts']:
            for name in p['names']:
                if name not in groups:
                    raise ValueError('Missing group: ' + name)
                for flip, key in enumerate(('positions', 'positionsFlipped')):
                    points = [q for ref in p['positionDefinitions'] for q in defs[ref][key]]
                    filters = (str(car), '%1') if entry.layout else flex_filters(role, name, flip)
                    if filters is None:
                        continue
                    if entry.mini:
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
                                      whitelisted_cars=filters[0], blacklisted_cars=filters[1]))
    emit(FORMATIONS / (entry.id + '.json'), dict(transport_mode='TRAIN', length=9 if entry.mini else 19,
                                                width=2, door_max=11, parts=parts))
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


def build_seats(groups, resolution):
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
    emit(SCRIPTS / 'qseat.json', dict(meshes=meshes), compact=True)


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


def script_entry(entry, rows):
    # Only dynamic Q1 trains should load the seat renderer. The two Q1
    # placements have distinct entry points, separate from the plain trains.
    if not rows:
        return 'led_mini.js' if entry.mini else 'led.js'
    filename = f'{entry.id}.js'
    spec = dict(car=entry.layout.index('Q1'), layouts=rows,
                texture=f'mtr:tokyu_2020/tokyu_{entry.series}.png')
    wrapper = '// Generated by scripts/build_body.py\n'
    if entry.mini:
        wrapper += 'var TOKYU_MINI = true;\n'
    wrapper += 'var TOKYU_Q1_CONFIG = ' + json.dumps(spec, indent=2) + ';\n'
    wrapper += 'include(Resources.id("tokyu2020:scripts/led.js"));\n'
    (SCRIPTS / filename).write_text(wrapper, encoding='utf-8')
    return filename


def registration(entry, cab, script):
    return dict(name=entry.name, color=cab['color'], description=entry.description,
                base_train_type='k_train_mini' if entry.mini else 'k_train_small',
                wikipedia_article=cab['wikipediaArticle'].rstrip('#'),
                model='mtr:tokyu_2020/tokyu_2020.bbmodel',
                texture_id=f'mtr:tokyu_2020/tokyu_{entry.series}',
                model_properties=f'mtr:tokyu_2020/formations/{entry.id}.json',
                gangway_connection_id='mtr:textures/entity/sp1900', train_barrier_id='',
                door_animation_type='STANDARD', render_door_overlay=False, rider_offset=0,
                speed_sound_base_id=cab['legacySpeedSoundBaseResource'], speed_sound_count=cab['legacySpeedSoundCount'],
                door_sound_base_id=cab['legacyDoorSoundBaseResource'], door_close_sound_time=cab['legacyDoorCloseSoundTime'],
                accel_sound_at_coast=False, const_playback_speed=False, script_files=['tokyu2020:scripts/' + script])


def main(source):
    with ZipFile(source, 'r') as archive:
        def load(id_):
            return json.loads(archive.read('assets/' + id_.replace(':', '/')))
        vehicles = {v['id'].removeprefix('tokyu_'): v for v in load('mtr:mtr_custom_resources.json')['vehicles']}
        model = load(vehicles['2020_series_cab_forwards']['models'][0]['modelResource'])
        FORMATIONS.mkdir(parents=True, exist_ok=True)
        SCRIPTS.mkdir(parents=True, exist_ok=True)
        groups = convert_model(archive, model)
        build_seats(groups, model['resolution'])
        (SCRIPTS / 'led_mini.js').write_text(
            '// Generated by scripts/build_body.py\nvar TOKYU_MINI = true;\n'
            'include(Resources.id("tokyu2020:scripts/led.js"));\n', encoding='utf-8')
        trains = {}
        # All liveries share the same screen cubes and cab offsets per length.
        geometry_written = set()
        for entry in catalogue():
            parts, rows = build_parts(load, vehicles, groups, entry)
            if entry.layout and entry.mini not in geometry_written:
                filename = 'led_geometry_mini.js' if entry.mini else 'led_geometry.js'
                build_led(groups, parts, entry.layout, filename)
                geometry_written.add(entry.mini)
            cab = vehicles[f'{entry.series}_series_cab_forwards']
            trains[entry.id] = registration(entry, cab, script_entry(entry, rows))
        emit(MTR / 'mtr_custom_resources.json', {'custom_trains': trains})
        (PACK / 'pack.png').write_bytes(archive.read('pack.png'))
        emit(PACK / 'pack.mcmeta', {'pack': {'pack_format': 15, 'description': 'Tokyu 2020 / 3020 / 6020 | NonPlayerCharacter | MTR3 + ANTE'}})
        for old in ('properties_3020_8car.json', 'properties_3020_mini_8car.json'):
            (BODY / old).unlink(missing_ok=True)
        print(f'Generated {len(trains)} Tokyu formations across {len(LINES)} liveries.')


if __name__ == '__main__':
    main(sys.argv[1])
