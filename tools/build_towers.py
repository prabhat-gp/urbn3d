"""The highest towers with their real outlines -> cities/CITY/towers.json: [name, metres, x, z, [x, z, x, z, …] around that]

  python tools/build_towers.py CITY WORK

cities/CITY/build.json says from which height on ("towersFrom"), which names are wrong in the map ("notTowers"),
and — where the box is much wider than the city, so that it reaches the skyline of the city next door — the
latitudes and longitudes inside which a tower is this city's own ("towersWithin"): [west, north, east, south].

The small boxes the city is made of end at 200 metres and have four corners. These towers are drawn on their own.
"""

import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import shapely

from city import believable, read_city
from common import read_json, write_json

city, work = read_city(sys.argv[1]), Path(sys.argv[2])
build = read_json(city.folder / 'build.json')
least, wrong = build['towersFrom'], build.get('notTowers', [])
own = build.get('towersWithin')  # [west, north, east, south] in degrees, or nothing
table = pq.read_table(work / 'ov/building.parquet', columns=['names', 'height', 'num_floors', 'geometry'])
floors = table['num_floors'].to_pylist()
heights = believable(table['height'].to_pylist(), floors, table['names'].to_pylist(), build.get('wrongHeights', []))


def is_ours(lat, lon):
    """A tower belongs to a city when the box is not much wider than it"""
    if not own:
        return True
    west, north, east, south = own
    return west <= lon <= east and south <= lat <= north


known = np.array([(count or 0) * 3.6 if np.isnan(height) else height for height, count in zip(heights, floors)])
rows = []
for i in np.argsort(-known, kind='stable'):
    if known[i] < least:
        break
    shape = shapely.from_wkb(table['geometry'][int(i)].as_py())
    lat, lon = shape.centroid.y, shape.centroid.x
    if not is_ours(lat, lon):
        continue
    shape = shapely.transform(shape, lambda c: np.column_stack(city.to_metres(c[:, 1], c[:, 0])))
    name = (table['names'][int(i)].as_py() or {}).get('primary') or ''
    x, z = shape.centroid.x, shape.centroid.y
    if name in wrong or not city.contains(x, z) or not 350 < shape.area < 6500 or any(abs(x - row[2]) + abs(z - row[3]) < 14 for row in rows):
        continue
    outline = shapely.get_coordinates(shapely.simplify(max(shapely.get_parts(shape), key=lambda part: part.area).exterior, 1.2))[:-1]
    rows.append([name, round(known[i]), round(x), round(z), [round(v, 1) for px, pz in outline for v in (px - x, pz - z)]])
write_json(city.folder / 'towers.json', rows)
print(len(rows), 'towers', [row[0] for row in rows if row[0]][:12])
