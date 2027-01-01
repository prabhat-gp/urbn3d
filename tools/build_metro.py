"""Metro lines, stations, exits and trains of a city, from OpenStreetMap -> public/data/CITY/net.json, and WORK/net.json for build_city.py

  python tools/build_metro.py CITY WORK

WORK/osm/metro.json has the relations, tracks and stations (get_metro.py). cities/CITY/build.json says which relations are a line, from when to
when its trains run, how often, and what a trip costs. There is no public timetable for these cities, so the trains follow those published numbers.
"""

import collections
import heapq
import json
import math
import re
import sys
from pathlib import Path

import pyarrow.parquet as pq
import shapely

from city import read_city
from common import distance, is_latin, only_letters, read_json, simplify, write_json

DAY_KINDS = ['weekday', 'monday', 'sunday', 'holiday']
STOP = 28  # seconds at a station
FASTEST, PICK_UP = 21, 0.85  # metres a second, and a second more
JOIN = 420  # metres: stops with one name this close are one station
EXITS_WITHIN = 330


def seconds_between(metres):
    """Speeds up, drives on, brakes."""
    to_full = FASTEST / PICK_UP
    if metres < FASTEST * to_full:
        return 2 * math.sqrt(metres / PICK_UP)
    return 2 * to_full + (metres - FASTEST * to_full) / FASTEST


def seconds_of(text):
    hours, minutes = text.split(':')
    return int(hours) * 3600 + int(minutes) * 60


def tidy(name):
    """Kirti Nagar (Blue Line) and Kirti Nagar (Green Line) are one station."""
    name = re.sub(r'\s*[\[(][^\])]*\bLine\b[^\])]*[\])]', '', name)
    return re.sub(r'\s+(RMRG |Metro )Station$| L\d$', '', name).strip()


class Tracks:
    """The rails as a net of points, to find the way along them."""

    def __init__(self, ways):
        self.number, self.next = {}, collections.defaultdict(list)
        ends = set()
        for way in ways:
            nodes = [self.node(point) for point in way]
            points = list(self.number)
            for a, b in zip(nodes, nodes[1:], strict=False):
                metres = distance(points[a], points[b])
                self.next[a].append((b, metres))
                self.next[b].append((a, metres))
            ends |= {nodes[0], nodes[-1]}
        self.points = list(self.number)
        for a in ends:  # where the map has a gap, or the rails go over to the other track
            for b, point in enumerate(self.points):
                metres = distance(self.points[a], point)
                if a != b and metres < 90:
                    self.next[a].append((b, metres * 3 + 5))
                    self.next[b].append((a, metres * 3 + 5))

    def node(self, point):
        return self.number.setdefault((round(point[0], 1), round(point[1], 1)), len(self.number))

    def nearest(self, place):
        return min(range(len(self.points)), key=lambda i: distance(self.points[i], place))

    def way(self, start, end):
        known, before, open_ = {start: 0}, {}, [(0, start)]
        while open_:
            metres, a = heapq.heappop(open_)
            if a == end:
                break
            if metres > known[a]:
                continue
            for b, more in self.next[a]:
                if metres + more < known.get(b, 1e18):
                    known[b], before[b] = metres + more, a
                    heapq.heappush(open_, (metres + more, b))
        if end not in known:
            return None
        way = [end]
        while way[-1] != start:
            way.append(before[way[-1]])
        return [self.points[i] for i in reversed(way)]


def dense(path, spacing=10):
    out = []
    for a, b in zip(path, path[1:], strict=False):
        count = max(1, int(distance(a, b) / spacing))
        out += [(a[0] + (b[0] - a[0]) * i / count, a[1] + (b[1] - a[1]) * i / count) for i in range(count)]
    return [*out, path[-1]]


def in_the_middle(path, other):
    """Between the two tracks, where the other one is beside this one."""
    line = shapely.linestrings(other)
    shapely.prepare(line)
    out = []
    for point in dense(path, 12):
        here = shapely.points(point)
        there = shapely.get_coordinates(shapely.line_interpolate_point(line, shapely.line_locate_point(line, here)))[0]
        apart = distance(point, there)
        out.append(((point[0] + there[0]) / 2, (point[1] + there[1]) / 2) if apart < 26 else point)
    for _ in range(3):  # softens the steps where the other track comes and goes
        out = [out[0], *(((a[0] + 2 * b[0] + c[0]) / 4, (a[1] + 2 * b[1] + c[1]) / 4) for a, b, c in zip(out, out[1:], out[2:], strict=False)), out[-1]]
    return out


def longer(path, metres):
    """Straight on behind the last station, where trains turn."""
    a, b = path[-4] if len(path) > 3 else path[0], path[-1]
    length = distance(a, b) or 1
    way = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    return [(b[0] + way[0] * i, b[1] + way[1] * i) for i in range(10, metres + 1, 10)]


class Metro:
    def __init__(self, city, work):
        self.city = city
        self.build = read_json(city.folder / 'build.json')
        elements = read_json(work / 'osm/metro.json')['elements']
        self.relations = {e['id']: e for e in elements if e['type'] == 'relation'}
        self.ways = {e['id']: e for e in elements if e['type'] == 'way' and 'geometry' in e}
        self.nodes = [e for e in elements if e['type'] != 'relation' and ('lat' in e or 'center' in e)]
        self.stations = []  # { name, local, hindi, x, z, spots }
        self.lines, self.patterns, self.starts = {}, [], collections.defaultdict(list)
        self.day_kinds = DAY_KINDS + ['saturday'] * any('saturday' in line for line in self.build['lines'].values())
        self.tunnels = self.tunnel_index()

    def xz(self, spot):
        return self.city.to_metres(spot['lat'], spot['lon'])

    def path_of(self, way):
        return [self.xz(point) for point in way['geometry'] if point]

    def tunnel_index(self):
        found = set()
        for way in self.ways.values():
            tags = way.get('tags', {})
            if tags.get('tunnel') == 'yes' or (tags.get('layer', '0').lstrip('-').isdigit() and int(tags.get('layer', '0')) < 0):
                found |= {(round(x / 25), round(z / 25)) for x, z in dense(self.path_of(way), 12)}
        return found

    def is_below(self, point):
        i, j = round(point[0] / 25), round(point[1] / 25)
        return any((i + a, j + b) in self.tunnels for a in (-1, 0, 1) for b in (-1, 0, 1))

    # stations

    def tags_near(self, name, place):
        """The names of a station in other languages, from the node of the station."""
        key = self.key_of(name)
        best = None
        for node in self.nodes:
            tags = node.get('tags', {})
            if tags.get('railway') == 'subway_entrance' or 'name' not in tags:
                continue
            metres = distance(self.xz(node.get('center', node)), place)
            if metres < 900 and self.key_of(tidy(tags.get('name:en', tags['name']))) == key and (best is None or metres < best[0]):
                best = metres, tags
        return best[1] if best else {}

    def key_of(self, name):
        name = self.build.get('join', {}).get(name, name)
        return only_letters(re.sub(r'\b(metro|station|monorail)\b', '', name, flags=re.IGNORECASE))

    def station_at(self, name, place):
        shown = self.build.get('rename', {}).get(name, name)
        key = self.key_of(shown)
        for i, station in enumerate(self.stations):
            if station['key'] == key and distance((station['x'], station['z']), place) < JOIN:
                station['spots'].append(place)
                return i
        tags = self.tags_near(name, place)
        own = self.build['language']
        # before the city's own language is read, which may be Hindi
        if hindi := self.build.get('hindi', {}).get(self.build.get('join', {}).get(shown, shown)):
            tags = tags | {'name:hi': hindi}
        self.stations.append(
            dict(
                key=key,
                name=self.build.get('join', {}).get(shown, shown),
                local=tags.get(f'name:{own}', ''),
                hindi=tags.get('name:hi', ''),
                x=place[0],
                z=place[1],
                spots=[place],
                below=0,
            )
        )
        return len(self.stations) - 1

    def stops_of(self, relation):
        named = {node['id']: node for node in self.nodes}
        stops = []
        for member in relation['members']:
            if not member['role'].startswith('stop') or member['type'] != 'node':
                continue
            place = self.xz(member)
            tags = named.get(member['ref'], {}).get('tags', {})
            name = tags.get('name:en') or tags.get('name') or self.nearest_name(place)
            if name:
                stops.append((tidy(name), place))
            else:
                print('   a stop without a name is left out', [round(value) for value in place])
        return stops[self.city.longest_part([place for _, place in stops])]

    def nearest_name(self, place):
        best = None
        for node in self.nodes:
            tags = node.get('tags', {})
            if tags.get('railway') not in ('station', 'halt') or 'name' not in tags:
                continue
            is_metro = tags.get('station') in ('subway', 'light_rail') or tags.get('subway') == 'yes' or 'etro' in str(tags.get('network')) + str(tags.get('operator'))
            metres = distance(self.xz(node.get('center', node)), place) + (0 if is_metro else 500)
            if best is None or metres < best[0]:
                best = metres, tags.get('name:en') or tags['name']
        if not best or best[0] > 700:
            return None
        return best[1]

    # lines

    def route(self, id):
        relation = self.relations[id]
        ways = [self.path_of(member) for member in relation['members'] if member['type'] == 'way' and member.get('geometry') and 'platform' not in member['role']]
        stops = self.stops_of(relation)
        tracks = Tracks([way for way in ways if len(way) > 1])
        nodes = [tracks.nearest(place) for _, place in stops]
        path = []
        for a, b in zip(nodes, nodes[1:], strict=False):
            part = tracks.way(a, b) or [tracks.points[a], tracks.points[b]]
            straight = distance(tracks.points[a], tracks.points[b])
            length = sum(distance(p, q) for p, q in zip(part, part[1:], strict=False))
            if length > straight * 2.2 + 400:
                print('   a long way round', id, round(length), 'm for', round(straight))
            path += part[1:] if path else part
        return stops, path

    def add_line(self, key, line):
        stops, path = [], []
        for pair in line['relations']:  # one after the other makes one line: [there, back]
            there = self.route(pair[0])
            back = self.route(pair[1]) if len(pair) > 1 else None
            part = in_the_middle(there[1], back[1][::-1]) if back else dense(there[1])
            if stops and distance(part[0], path[-1]) > distance(part[-1], path[-1]):
                part, there = part[::-1], (there[0][::-1], None)
            stops += there[0][1:] if stops else there[0]
            path += part
        path = simplify(path, 1.2)
        points = dense(path, 20)
        lengths = [0.0]
        for a, b in zip(points, points[1:], strict=False):
            lengths.append(lengths[-1] + distance(a, b))
        total = lengths[-1]
        numbers, marks = [], []
        for name, place in stops:
            i = min(range(len(points)), key=lambda n: distance(points[n], place))
            numbers.append(self.station_at(name, points[i]))
            marks.append(lengths[i])
        below = [self.is_below(point) if line.get('below') is None else line['below'] for point in points]
        parts = self.stretches(below, lengths)
        for number, mark in zip(numbers, marks, strict=True):
            if any(a < mark < b for a, b in parts):
                self.stations[number]['below'] = 1
        tails = [longer(simplify(points[::-1], 2), 310), longer(simplify(points, 2), 310)]
        self.lines[key] = dict(
            name=line['name'],
            kn=line.get('local', ''),
            c=line['colour'],
            st=numbers,
            path=[round(value) for point in path for value in point],
            ug=[[round(max(0, a / total), 4), round(min(1, b / total), 4)] for a, b in parts],
            tail=[[round(value, 1) for point in tail[1::2] for value in point] for tail in tails],
        )
        self.add_trains(key, line, numbers, marks)
        km = round(total / 1000, 1)
        print(key, len(numbers), 'stations', km, 'km, below ground', [f'{a / 1000:.1f}-{b / 1000:.1f}' for a, b in parts])
        return points, tails, parts, lengths

    @staticmethod
    def stretches(below, lengths):
        parts, start = [], None
        for is_below, metres in zip([*below, False], [*lengths, lengths[-1]], strict=True):
            if is_below and start is None:
                start = metres
            if not is_below and start is not None:
                if parts and start - parts[-1][1] < 500:
                    parts[-1][1] = metres
                else:
                    parts.append([start, metres])
                start = None
        return [part for part in parts if part[1] - part[0] > 300]

    def add_trains(self, key, line, numbers, marks):
        runs = [seconds_between(abs(b - a)) for a, b in zip(marks, marks[1:], strict=False)]
        # as long as the published trip from end to end takes, where that is known
        slower = (line['minutes'] * 60 - STOP * (len(runs) - 1)) / sum(runs) if 'minutes' in line else 1
        for direction in (1, -1):
            order = list(range(len(numbers)))[::direction]
            arrivals, departures, time = [-45], [0], 0
            for a, b in zip(order, order[1:], strict=False):
                time += runs[min(a, b)] * slower
                arrivals.append(round(time))
                time += STOP
                departures.append(round(time))
            departures[-1] = arrivals[-1] + 100
            platform = '12'[direction < 0] if not line.get('platforms') else line['platforms'][direction < 0]
            self.patterns.append(
                dict(l=key, dir=direction, s=[numbers[i] for i in order], pf=platform * len(order), a=arrivals, d=departures)
            )
            for kind in self.day_kinds:
                # Saturday, Sunday and holidays may have hours of their own, or no trains: None
                hours = line.get('sunday' if kind == 'holiday' else kind, {})
                self.starts[kind].append([] if hours is None else self.starts_of(line | hours, kind, direction))

    @staticmethod
    def starts_of(line, kind, direction):
        # one time for both ends, or [from the first station, from the last one]
        first, last = (seconds_of(line[key] if isinstance(line[key], str) else line[key][direction < 0]) for key in ('first', 'last'))
        peak, calm = (round(minutes * 60) for minutes in line['every'])
        starts, time = [], first
        # hours in the middle of the day without trains
        stop, again = (seconds_of(clock) for clock in line.get('pause', ('0:00', '0:00')))
        while time < last:
            if stop < time < again:
                time = again
            starts.append(time)
            hour = time / 3600
            is_peak = kind in ('weekday', 'monday') and (8 <= hour < 11.5 or 17 <= hour < 21)
            time += peak if is_peak else calm if 7 <= hour < 22 else round(calm * 1.25)
        return [*starts, last]

    # what a trip costs

    def fares(self):
        """From the shortest way, in kilometres or stations for each company, and its price list."""
        lists, by_stations = self.build['fares'], self.build.get('faresBy') == 'stations'
        following = collections.defaultdict(list)
        for key, line in self.lines.items():
            points = [(self.stations[i]['x'], self.stations[i]['z']) for i in line['st']]
            for a, b, p, q in zip(line['st'], line['st'][1:], points, points[1:], strict=False):
                company = self.build['lines'][key].get('fare', 'all')
                km = distance(p, q) / 1000 * 1.05
                share = 1 if by_stations else km
                following[a].append((b, km, share, company))
                following[b].append((a, km, share, company))

        def price(company, share):
            return next((rupees for up_to, rupees in lists[company] if share <= up_to), lists[company][-1][1])

        steps, text = [0], []
        for start in range(len(self.stations)):
            known, open_ = {start: 0}, [(0, start, ())]
            cost = {start: 0}
            while open_:
                km, a, parts = heapq.heappop(open_)
                if km > known[a]:
                    continue
                cost[a] = sum(price(company, share) for company, share in parts)
                for b, more, share, company in following[a]:
                    if km + more < known.get(b, 1e9):
                        known[b] = km + more
                        whole = dict(parts)
                        whole[company] = whole.get(company, 0) + share
                        heapq.heappush(open_, (km + more, b, tuple(sorted(whole.items()))))
            for end in range(len(self.stations)):
                rupees = cost.get(end, 0)
                if rupees not in steps:
                    steps.append(rupees)
                text.append(chr(48 + steps.index(rupees)))
        return steps, ''.join(text)

    def exits(self):
        found, taken = [], set()
        for node in self.nodes if self.stations else []:
            tags = node.get('tags', {})
            if tags.get('railway') != 'subway_entrance':
                continue
            place = self.xz(node.get('center', node))
            near = min(
                range(len(self.stations)),
                key=lambda i: min(distance(place, spot) for spot in self.stations[i]['spots']),
            )
            if min(distance(place, spot) for spot in self.stations[near]['spots']) > EXITS_WITHIN:
                continue
            name = tags.get('name:en') or tags.get('name', '')
            sign = re.search(r'(?:gate|exit|entry|entrance)?\s*(?:no\.?)?\s*([A-Z]?\d{1,2}[A-Z]?|[A-Z]\d?)$', name, re.IGNORECASE)
            letter = (tags.get('ref') or (sign[1] if sign and len(name) < 14 else '')).upper()[:3]
            if letter and (near, letter) in taken:
                continue
            taken.add((near, letter))
            found.append([near, letter, round(place[0]), round(place[1]), '', {'yes': 1, 'no': 2}.get(tags.get('wheelchair'), 0)])
        return sorted(found, key=lambda e: (e[0], e[1] or '~'))

    def ids(self):
        out = []
        for station in self.stations:
            words = re.findall('[A-Za-z0-9]+', station['name'])
            id = (''.join(word[0] for word in words) if len(words) > 2 else ''.join(words)[:4]).upper()
            while id in out:
                id = re.sub(r'\d*$', lambda m: str(int(m[0] or 1) + 1), id)
            out.append(id)
        return out


KINDS = {
    'shopping_mall': 'Mall', 'hospital': 'Hospital', 'college_university': 'College', 'museum': 'Museum', 'stadium_arena': 'Stadium',
    'train_station': 'Railway station', 'park': 'Park', 'hindu_place_of_worship': 'Temple', 'muslim_place_of_worship': 'Sight',
    'christian_place_of_worship': 'Sight', 'sikh_place_of_worship': 'Sight', 'monument': 'Sight', 'beach': 'Sight', 'movie_theater': 'Cinema',
    'theatre_venue': 'Theatre', 'airport': 'Airport', 'art_gallery': 'Museum', 'zoo': 'Sight', 'embassy': 'Office',
}  # fmt: skip
WORDS = {
    'Hospital': r'hospital|institute|medical', 'College': r'college|universit|institute|school of|iit', 'Railway station': r'station|terminus|junction',
    'Park': r'park|garden|udyan|maidan|bagh|lake', 'Mall': r'mall|market|plaza|square|center|centre|city', 'Airport': r'airport',
    'Sight': r'temple|church|mosque|masjid|dargah|cathedral|fort|gate|memorial|beach|chowpatty|monument|gurudwara|basilica|tomb|palace|zoo',
    'Museum': r'museum|gallery|planetarium|science', 'Stadium': r'stadium|ground|arena', 'Temple': r'temple|mandir|math|swami|devi|ganesh|shiv|ram',
}  # fmt: skip


def places_of(city, work, stations):
    """What people search for: areas, sights, hospitals and so on, near the stations."""
    spots = shapely.STRtree([shapely.Point(s['x'], s['z']) for s in stations])
    found = [[name, kind, *(round(v) for v in city.to_metres(lat, lon)), '', other] for name, kind, lat, lon, other in read_json(city.folder / 'build.json')['places']]
    seen = {only_letters(name) for name, *_ in found}
    table = pq.read_table(work / 'ov/division.parquet', columns=['names', 'subtype', 'geometry'])
    for names, kind, point in zip(table['names'].to_pylist(), table['subtype'].to_pylist(), shapely.from_wkb(table['geometry'].to_numpy(zero_copy_only=False)), strict=True):
        x, z = city.to_metres(point.y, point.x)
        english = dict(names['common'] or []).get('en')
        name = english or names['primary']
        if (kind == 'microhood' and not english) or not city.contains(x, z) or only_letters(name) in seen or not is_latin(name) or re.search(r'\bWard\b', name):
            continue
        seen.add(only_letters(name))
        found.append([name, 'Area', round(x), round(z)])
    areas = len(found)
    table = pq.read_table(work / 'ov/place.parquet', columns=['names', 'basic_category', 'confidence', 'websites', 'socials', 'phones', 'geometry'], filters=[('basic_category', 'in', list(KINDS))])
    rows = []
    for row in table.to_pylist():
        kind, name = KINDS[row['basic_category']], row['names']['primary']
        if row['confidence'] < 0.86 or not 5 < len(name) < 46 or not is_latin(name) or not re.fullmatch(r'[\w .,&()\'’-]+', name) or name.isupper() or not re.search(WORDS.get(kind, '.'), name, re.IGNORECASE):
            continue
        rows.append((row['confidence'] + 0.05 * sum(bool(row[key]) for key in ('websites', 'socials', 'phones')), kind, name, shapely.from_wkb(row['geometry'])))
    count = collections.Counter()
    for _, kind, name, point in sorted(rows, key=lambda row: (-row[0], row[2])):
        x, z = city.to_metres(point.y, point.x)
        key = only_letters(name)
        if key in seen or 'metro' in key or count[kind] >= 260 or not city.contains(x, z):
            continue
        if stations and not len(spots.query(shapely.points(x, z), predicate='dwithin', distance=2600)):
            continue
        seen.add(key)
        count[kind] += 1
        found.append([name, kind, round(x), round(z)])
    print('places', len(found), 'areas', areas, dict(count))
    return found


def outline_of(city, work):
    """The official border, for the district on the map: from OpenStreetMap (WORK/osm/border.json)."""
    path = work / 'osm/border.json'
    if not path.exists():  # the map has none: the corners of what is built
        return [city.west, city.north, city.east, city.north, city.east, city.south, city.west, city.south]
    ways = [city_ring(city, m['geometry']) for r in read_json(path)['elements'] for m in r['members'] if m['role'] == 'outer' and m.get('geometry')]
    whole = shapely.union_all(shapely.get_parts(shapely.polygonize([shapely.union_all([shapely.linestrings(way) for way in ways])])).tolist()).buffer(60).buffer(-60)
    shown = shapely.box(city.west, city.north, city.east, city.south)  # a city may have a larger part far outside
    largest = max(shapely.get_parts(whole).tolist(), key=lambda part: part.intersection(shown).area)
    ring = shapely.get_coordinates(shapely.simplify(shapely.get_exterior_ring(largest), 110))
    print('district', [round(v / 1000, 1) for v in largest.bounds], len(ring), 'points')
    return [round(v) for v in ring.ravel()]


def city_ring(city, geometry):
    return [city.to_metres(point['lat'], point['lon']) for point in geometry]


def main():
    city, work = read_city(sys.argv[1]), Path(sys.argv[2])
    metro = Metro(city, work)
    elevated, axes = [], []
    for key, line in metro.build['lines'].items():
        points, tails, parts, lengths = metro.add_line(key, line)
        run = []
        for point, metres in zip(points, lengths, strict=True):
            if any(a - 30 < metres < b + 30 for a, b in parts):
                if len(run) > 1:
                    elevated.append(run)
                run = []
            else:
                run.append(point)
        if len(run) > 1:
            elevated.append(run)
        for end, tail in ((points[0], tails[0]), (points[-1], tails[1])):
            if not metro.is_below(end):
                elevated.append([end, *tail[1::2]])
        for number in metro.lines[key]['st']:
            station = metro.stations[number]
            if not station['below']:
                i = min(range(len(points)), key=lambda n: distance(points[n], (station['x'], station['z'])))
                axes.append(points[max(0, i - 4) : i + 5])
    ids, (steps, fares), exits = metro.ids(), metro.fares(), metro.exits()
    alias, hindi, local = (metro.build.get(key, {}) for key in ('alias', 'hindi', 'local'))
    # A planned line is not in the map, so this tool cannot build it: it is drawn from the timetable
    # data by hand, or by a city's own build_future.py. Keep whatever the city already has, or a
    # rebuild of an open line would quietly drop the line that is still to come.
    future = []
    if (city.data / 'net.json').exists():
        try:
            future = json.loads((city.data / 'net.json').read_text(encoding='utf8')).get('fut', [])
        except (OSError, ValueError):
            future = []
    future = metro.build.get('future', future)
    stations = [
        [id, s['name'], s['name'], local.get(s['name']) or s['local'] or s['hindi'], round(s['x']), round(s['z']), s['below'], alias.get(s['name'], ''), hindi.get(s['name']) or s['hindi'] or s['local']]
        for id, s in zip(ids, metro.stations, strict=True)
    ]
    net = dict(
        feed='', valid='', st=stations, lines=metro.lines, pat=metro.patterns, svc=metro.starts, exceptions={},
        fares=fares, fareSteps=steps, change={}, ent=exits, over=[], places=places_of(city, work, metro.stations), fut=future, district=outline_of(city, work),
    )  # fmt: skip
    city.data.mkdir(parents=True, exist_ok=True)
    write_json(city.data / 'net.json', net)
    write_json(city.data / 'buses.json', None)
    for name in ('walks', 'busways'):
        (city.data / f'{name}.bin').write_bytes(b'')
    write_json(work / 'net.json', dict(elevated=elevated, station_axes=axes, exits=[e[2:4] for e in exits], bridges=[]))
    changes = [s['name'] for i, s in enumerate(metro.stations) if sum(i in line['st'] for line in metro.lines.values()) > 1]
    print(len(stations), 'stations', len(exits), 'exits, change at', changes)
    print('no local name', [s['name'] for s in metro.stations if not s['local']], 'no Hindi', len([1 for s in metro.stations if not s['hindi']]))
    print('fares', steps, (city.data / 'net.json').stat().st_size // 1000, 'KB')


if __name__ == '__main__':
    main()
