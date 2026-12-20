"""Tokyu service formations in car-number order; T denotes a plain roof, not traction.
Reference: https://ja.wikipedia.org/wiki/東急2020系電車 (各系列の編成表).
"""
from dataclasses import dataclass

LINES = {'2020': 'Den-en-toshi', '3020': 'Meguro', '6020': 'Ōimachi'}
NORMAL = {
    '2020': [('10', '', 'Standard ten-car formation', 'H T D T T A T T D E')],
    '3020': [('6', '', 'Original six-car formation before extension to eight cars', 'H T D T D E'),
             ('8', '', 'Eight-car formation after the extension', 'H T D T T T D E')],
    '6020': [('5', '6050', '6050 subseries for local services', 'H A T D E'),
             ('7', '', 'Original express formation before Q-SEAT was introduced', 'H T D T T D E'),
             ('7_q1', 'Q-SEAT, dynamic', 'Express formation with reversible Q-SEAT seating in car 3', 'H T Q1 T T D E'),
             ('7_q2', 'Q-SEAT, longitudinal', 'Express formation with fixed longitudinal Q-SEAT seating in car 3', 'H T Q2 T T D E')],
}


@dataclass(frozen=True)
class Formation:
    series: str
    mini: bool
    key: str
    variant: str
    layout: tuple  # Empty for flexible length, including a single double-ended car.
    detail: str = ''

    @property
    def id(self):
        size = 'mini' if self.mini else 'normal'
        return f'tokyu_{self.series}_{size}_{self.key}'

    @property
    def name(self):
        count = f'{len(self.layout)}-car' if self.layout else ('flexible length' if self.mini else 'Flexible length')
        labels = ('Mini' if self.mini else '', self.variant, count)
        return f"Tokyu {self.series} Series ({', '.join(filter(None, labels))})"

    @property
    def description(self):
        livery = f'{LINES[self.series]} Line Livery'
        if not self.layout:
            return livery + ' without pantograph'
        if self.mini:
            livery += ' with pantographs'
        return f'{livery}\n{self.detail}' if self.detail else livery


def catalogue():
    for series, fixed in NORMAL.items():
        yield Formation(series, True, '4', '', tuple('HABE'))
        if series == '6020':
            yield Formation(series, True, '4_q1', 'Q-SEAT', ('H', 'Q1', 'T', 'E'),
                            'Reversible Q-SEAT seating in car 2')
        yield Formation(series, True, '6', '', tuple('HATTBE'))
        yield Formation(series, True, 'flex', '', ())
        for key, label, detail, roles in fixed:
            yield Formation(series, False, key, label, tuple(roles.split()), detail)
        yield Formation(series, False, 'flex', '', ())
