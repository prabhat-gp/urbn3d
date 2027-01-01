"""Turns raw map data into the small files the 3D view streams.

  python tools/build_city.py CITY WORK

WORK holds the downloads (see README.md): ov/building.parquet, ov/segment.parquet, ov/wide_water.parquet, heights.npz, sat.png, net.json
public/data/CITY gets city/ with one small .bin file per 2 km block (buildings, roads, trees), plus far.bin: big buildings, roads.bin: main
roads, and base.json: how built-up each 200 m square is, for the whole city. Far views need only those.

Units are metres from the middle of the city: x to the east, z to the south.
"""
import base64, glob, json, math, multiprocessing as mp, os, pickle, struct, sys, time
import numpy as np, pyarrow.parquet as pq, shapely, shapely.ops
from PIL import Image, ImageDraw
from build_roads import main_roads
from city import Hills, believable, read_city
from columns import pack_bytes, pack_shorts

CITY, WORK = read_city(sys.argv[1]), sys.argv[2]
OUT = str(CITY.data)
LON0, LAT0, KX, KZ = CITY.lon, CITY.lat, CITY.metresPerLon, CITY.metresPerLat
X0, X1, Z0, Z1 = CITY.west, CITY.east, CITY.north, CITY.south          # area covered
CELL, BLOCK = 1000, 2000
FAR_BUILDINGS = 42000
SITE = 40000                                            # square metres
SAT = (CITY.pictures['soil'][0], CITY.pictures['soil'][1], CITY.pictures['soil'][0] + CITY.pictures['soil'][2], CITY.pictures['soil'][1] + CITY.pictures['soil'][2])  # what sat.png shows
OWN = json.loads((CITY.folder / 'build.json').read_text(encoding='utf-8')) if (CITY.folder / 'build.json').exists() else {}
TOWERS = OWN.get('towers', [])                          # towers the map data gets wrong: lat, lon, width, depth, angle, height
MODELS = OWN.get('models', [])                          # drawn as their own models by the 3D view, so their boxes are left out: lat, lon, radius
UNDER = OWN.get('under', [])                            # outlines of underground stations without the mark that says so: lat, lon, radius
HUTS = OWN.get('huts', [])                              # areas so dense that the map has only some of their houses: outlines of lat, lon
WRONG = OWN.get('wrongHeights', [])                     # names of houses whose height is wrong in the map
AREAS = OWN.get('areas', [])                             # an area whose houses are all one published height: lat, lon, radius, floors, and the area of a single one of them
NAMES = None                                             # the name of each box, kept beside it so "areas" can leave one kind out
t0 = time.time()
def say(*a): print(f'{time.time() - t0:5.1f}s', *a, flush=True)
def to_m(c): return np.column_stack(((c[:, 0] - LON0) * KX, -(c[:, 1] - LAT0) * KZ))


def far_file(x, z, looks):
    """far.bin, read by city-format.js: the middles in metres, then width, depth, direction and height. Neighbours next to each other, so it gets small"""
    order = np.lexsort((x, z, x // 250)); return pack_shorts(np.column_stack((x, z))[order]) + pack_bytes(looks[order])


def height_map():
    """metres, from the 90 m squares of get_heights.py. A square without buildings takes the mean of those around it"""
    data = np.load(f'{WORK}/heights.npz'); a = data['heights'] / 10; (sx, sy), west, north = data['step'], data['west'], data['north']
    for _ in range(3):
        p = np.pad(a, 1); known = np.pad((a > 0).astype(float), 1); total = sum(np.roll(p, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)); n = sum(np.roll(known, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)); a = np.where(a > 0, a, (total / np.maximum(n, 1))[1:-1, 1:-1])
    def look(x, z):
        lat, lon = LAT0 - z / KZ, LON0 + x / KX
        return a[np.clip(((north - lat) / sy).astype(int), 0, a.shape[0] - 1), np.clip(((lon - west) / sx).astype(int), 0, a.shape[1] - 1)]
    return look


def split(g, ang):
    """an L, U or T shaped plan becomes a few boxes in the same direction"""
    c, s = math.cos(ang), math.sin(ang)
    r = shapely.transform(g, lambda p: np.column_stack((p[:, 0] * c + p[:, 1] * s, -p[:, 0] * s + p[:, 1] * c)))
    out = []
    def go(q, depth):
        A = shapely.area(q)
        if A < 45: return
        x0, y0, x1, y1 = shapely.bounds(q); w, d = x1 - x0, y1 - y0
        if depth == 0 or A / (w * d) > .86:
            k = math.sqrt(min(1, A / (w * d))) if A / (w * d) < .8 else 1
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2; out.append((mx * c - my * s, mx * s + my * c, w * k, d * k, A)); return
        if w > d: m = (x0 + x1) / 2; h = ((x0, y0, m, y1), (m, y0, x1, y1))
        else: m = (y0 + y1) / 2; h = ((x0, y0, x1, m), (x0, m, x1, y1))
        for b in h: go(shapely.clip_by_rect(q, *b), depth - 1)
    go(r, 3); return out


def boxes(part):
    """footprints of one half of the file -> x, z, width, depth, angle, area, height hint, floors hint, kind"""
    k, n = part; f = pq.ParquetFile(f'{WORK}/ov/building.parquet'); out = []
    for rg in range(k, f.num_row_groups, n):
        t = f.read_row_group(rg, columns=['geometry', 'names', 'height', 'num_floors', 'class', 'is_underground', 'level'])
        g = shapely.from_wkb(t['geometry'].to_numpy(zero_copy_only=False)); H = believable(t['height'].to_pylist(), t['num_floors'].to_pylist(), t['names'].to_pylist() if WRONG else None, WRONG); F = t['num_floors'].to_numpy(zero_copy_only=False).astype(float)
        low = np.isin(np.array(t['class'].to_pylist(), dtype=object).astype(str), ['roof', 'shed', 'garage', 'garages', 'industrial', 'warehouse', 'hangar', 'carport', 'greenhouse', 'stadium', 'grandstand'])
        rail = np.array(t['class'].to_pylist(), dtype=object) == 'train_station'; below = rail & (np.array([v or 0 for v in t['level'].to_pylist()]) < 0) | np.array([bool(v) for v in t['is_underground'].to_pylist()])
        g = shapely.transform(g, to_m); A = shapely.area(g); b = shapely.bounds(g); cx, cz = (b[:, 0] + b[:, 2]) / 2, (b[:, 1] + b[:, 3]) / 2
        ok = (A > 20) & (A < 90000) & (cx > X0) & (cx < X1) & (cz > Z0) & (cz < Z1) & ~below
        for la, lo, rad in UNDER: ok &= ~(rail & (np.hypot(cx - (lo - LON0) * KX, cz + (la - LAT0) * KZ) < rad))
        g, A, H, F, low = g[ok], A[ok], H[ok], F[ok], low[ok]
        o = shapely.oriented_envelope(g); good = (shapely.get_type_id(o) == 3); g, A, H, F, low, o = g[good], A[good], H[good], F[good], low[good], o[good]
        p = shapely.get_coordinates(shapely.get_exterior_ring(o)).reshape(-1, 5, 2); e, q = p[:, 1] - p[:, 0], p[:, 2] - p[:, 1]
        w, d = np.hypot(*e.T), np.hypot(*q.T); an = np.arctan2(e[:, 1], e[:, 0]); c = (p[:, 0] + p[:, 2]) / 2; fill = np.clip(A / np.maximum(w * d, 1), .3, 1)
        cut = (A > 350) & (fill < .8); k2 = np.sqrt(np.where(fill < .9, fill, 1))
        names = np.array([(nam or {}).get('primary') or '' for nam in t['names'].to_pylist()], dtype=object)[ok][good]
        r = np.column_stack((c, w * k2, d * k2, an, A, H, F, low)); out.append((r[~cut], names[~cut]))
        for i in np.nonzero(cut)[0]:
            s = split(g[i], an[i]); out.append((np.array([(x, z, a, b2, an[i], A[i], H[i], F[i], low[i]) for x, z, a, b2, _ in s]).reshape(-1, 9), np.full(len(s), names[i], dtype=object)))
    boxes_out, names_out = zip(*out)
    np.save(f'{WORK}/names.{part[0]}.npy', np.concatenate(names_out))
    return np.vstack(boxes_out)


def heights(B, look, rng):
    x, z, w, d, _, A, H, F, low = B.T; n = len(B); r = rng.random(n); m = np.maximum(look(x, z), 3.5)
    big = np.clip((A - 60) / 340, 0, 1); base = m * (.7 + .55 * r); h = np.minimum(base, 7.5 + 7 * r) * (1 - big) + base * 1.12 * big
    h = np.minimum(h, 4.2 * np.minimum(w, d) + 2); h = np.where(low > 0, np.clip(h, 4, 11), h); h = np.maximum(1, np.round(h / 3.2)) * 3.2 + .7 + .4 * r
    h = np.where(F > 0, F * 3.2 + 1, h); return np.clip(np.where(H > 0, H, h), 3, 200)


def huts(B, cells, rng):
    """small houses wall to wall between those of the map, with lanes one person wide -> the same columns as boxes(), and heights"""
    out, high = [], []
    for area in HUTS:
        ring = to_m(np.array(area)[:, ::-1]); x0, z0 = ring.min(0) - 5; x1, z1 = ring.max(0) + 5; size = int(x1 - x0), int(z1 - z0)
        sheet = Image.new('1', size, 1); pen = ImageDraw.Draw(sheet); pen.polygon([(x - x0, z - z0) for x, z in ring], fill=0)     # 1 where nothing may stand, one dot a metre
        for v in cells.values():
            for c, _, p in v:
                if (p.max(0) > (x0, z0)).all() and (p.min(0) < (x1, z1)).all(): pen.line([(x - x0, z - z0) for x, z in p], fill=1, width=(20, 18, 17, 15, 13, 7, 5)[c], joint='curve')
        near = B[(B[:, 0] > x0) & (B[:, 0] < x1) & (B[:, 1] > z0) & (B[:, 1] < z1)]
        def corners(x, z, w, d, a): c, s = math.cos(a), math.sin(a); return [(x - x0 + i * w / 2 * c - j * d / 2 * s, z - z0 + i * w / 2 * s + j * d / 2 * c) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for b in near: pen.polygon(corners(*b[:5]), fill=1)
        taken = np.array(sheet); tree = shapely.STRtree(shapely.points(near[:, :2])); n = len(out)
        for least, most in ((6, 11), (4.5, 7), (3, 4.5)):                                                                        # the larger ones first
            x, z = (v.ravel() + rng.uniform(-1, 1, v.size) for v in np.meshgrid(np.arange(x0 + 3, x1 - 3, least * .7), np.arange(z0 + 3, z1 - 3, least * .7)))
            turn = near[tree.nearest(shapely.points(x, z)), 4]                                                                   # in line with the next house
            for px, pz, a in zip(x, z, turn):
                if taken[int(pz - z0), int(px - x0)]: continue
                w, d = rng.uniform(least, most), rng.uniform(least, least + 2); u, v = np.meshgrid(np.linspace(-.5, .5, 7), np.linspace(-.5, .5, 7)); c, s = math.cos(a), math.sin(a); i = (px - x0 + u * w * c - v * d * s).astype(int), (pz - z0 + u * w * s + v * d * c).astype(int)
                if taken[np.clip(i[1], 0, size[1] - 1), np.clip(i[0], 0, size[0] - 1)].any(): continue
                for r in range(-1, 2): taken[np.clip(i[1] + r, 0, size[1] - 1), np.clip(i[0], 0, size[0] - 1)] = taken[np.clip(i[1], 0, size[1] - 1), np.clip(i[0] + r, 0, size[0] - 1)] = True
                out.append((px, pz, w, d, a, w * d, np.nan, 0, 0)); high.append(3.2 + (rng.random() < .45) * 2.8 + rng.random() * .9)
        say('huts', len(out) - n)
    return np.array(out).reshape(-1, 9), np.array(high)


def q_size(v): return np.clip(np.round(np.sqrt(np.clip(v, 0, 160) / 160) * 255), 1, 255).astype(np.uint8)
def q_ang(a): return np.round((a % math.pi) / math.pi * 256).astype(int).astype(np.uint8)
def q_high(h): return np.clip(np.round(np.sqrt(h / 200) * 255), 1, 255).astype(np.uint8)


ROAD = {'motorway': 0, 'trunk': 1, 'primary': 2, 'secondary': 3, 'tertiary': 4, 'residential': 5, 'unclassified': 5, 'living_street': 5, 'unknown': 5, 'service': 6}
SHORT_TUNNEL = 90                                       # metres: an underpass. The 3D view has no road tunnels, and a gap in the street looks worse than a crossing
def tunnels_cut(g, flags):
    """the parts of a road that are not in a long tunnel. A flag without "between" counts for all of it"""
    dark = [r.get('between') or [0, 1] for r in (flags or []) if 'is_tunnel' in (r['values'] or [])]; long = g.length
    dark = [(a, b) for a, b in dark if (b - a) * long > SHORT_TUNNEL]
    if not dark: return [g]
    out, at = [], 0
    for a, b in sorted(dark):
        if a > at: out.append(shapely.ops.substring(g, at, a, normalized=True))
        at = max(at, b)
    if at < 1: out.append(shapely.ops.substring(g, at, 1, normalized=True))
    return [p for p in out if p.length > 1]


def joining(g, short):
    """which of the short pieces lead from one road to another. Without them there are holes in the streets: between the two sides of an avenue, at a crossing"""
    ends = shapely.points(np.vstack((shapely.get_coordinates(shapely.get_point(g, 0)), shapely.get_coordinates(shapely.get_point(g, -1))))); n = len(g); tree = shapely.STRtree(g); out = short.copy()
    for _ in range(4):                                  # a row of short pieces goes when its last one leads nowhere
        i = np.nonzero(out)[0]; free = np.zeros(n, bool)
        for e in (0, n):
            a, b = tree.query(ends[i + e], predicate='dwithin', distance=.3); ok = (b != i[a]) & (~short | out)[b]; free[np.setdiff1d(i, i[a[ok]])] = True
        if not free.any(): break
        out &= ~free
    return out


def roads(_):
    """polylines cut into 1 km cells: {cell: [(class, oneway, points)]}"""
    t = pq.read_table(f'{WORK}/ov/segment.parquet', columns=['class', 'subtype', 'geometry', 'access_restrictions', 'road_flags']); cl = t['class'].to_pylist(); sub = t['subtype'].to_pylist(); acc = t['access_restrictions'].to_pylist(); fl = t['road_flags'].to_pylist()
    keep = np.array([s == 'road' and c in ROAD for s, c in zip(sub, cl)]); idx = np.nonzero(keep)[0]
    one = lambda a: any(r['access_type'] == 'denied' and r.get('when') and r['when'].get('heading') == 'backward' and not r['when'].get('mode') for r in (a or []))
    code = np.array([ROAD[cl[i]] for i in idx]); ow = np.array([one(acc[i]) for i in idx]); g = shapely.transform(shapely.from_wkb(t['geometry'].to_numpy(zero_copy_only=False)[idx]), to_m)
    parts = [tunnels_cut(s, fl[i]) if fl[i] else [s] for s, i in zip(g, idx)]; n = [len(p) for p in parts]; g, code, ow = np.array([s for p in parts for s in p]), np.repeat(code, n), np.repeat(ow, n)
    L = shapely.length(g); short = (L <= 12) | ((code == 6) & (L < 45)); ok = ~short | joining(g, short); say('short pieces', int(short.sum()), 'that join streets', int(ok[short].sum())); g, code, ow = g[ok], code[ok], ow[ok]
    cells = {}
    for c in range(7):
        for w in (False, True):
            s = g[(code == c) & (ow == w)]
            if not len(s): continue
            # two-way streets are joined end to end to save space; one-way ones keep their direction
            s = shapely.get_parts(shapely.line_merge(shapely.multilinestrings(s), directed=w)); s = shapely.simplify(s, .9)
            xy, ix = shapely.get_coordinates(s, return_index=True); cut = np.nonzero(np.diff(ix))[0] + 1
            for p in np.split(xy, cut):
                # long straights get extra points: steps are stored in one byte, and cells need a point near their edge
                n = np.maximum(1, np.ceil(np.hypot(*np.diff(p, axis=0).T) / 110)).astype(int); q = [p[0]]
                for a, b, k in zip(p[:-1], p[1:], n): q.extend(a + (b - a) * j / k for j in range(1, k + 1))
                q = np.array(q); mid = np.floor((q[:-1] + q[1:]) / 2 / CELL).astype(int); st = 0
                for i in range(1, len(mid) + 1):
                    if i == len(mid) or (mid[i] != mid[st]).any() or i - st > 200: cells.setdefault(tuple(mid[st]), []).append((c, w, q[st:i + 1])); st = i
    return cells


class Mask:
    """which 3 m squares are taken by a building or a road"""
    S = 3
    def __init__(self): self.w, self.h = (X1 - X0) // self.S, (Z1 - Z0) // self.S; self.m = np.zeros((self.h, self.w), np.uint8)
    def put(self, x, z):
        i, j = ((x - X0) / self.S).astype(int), ((z - Z0) / self.S).astype(int); ok = (i >= 0) & (j >= 0) & (i < self.w) & (j < self.h); self.m[j[ok], i[ok]] = 1
    def free(self, x, z): return self.m[np.clip(((z - Z0) / self.S).astype(int), 0, self.h - 1), np.clip(((x - X0) / self.S).astype(int), 0, self.w - 1)] == 0
    def boxes(self, x, z, w, d, a):
        c, s = np.cos(a), np.sin(a); nu, nv = np.minimum(np.ceil(w / 2.6), 40).astype(int) + 1, np.minimum(np.ceil(d / 2.6), 40).astype(int) + 1; k = nu * 64 + nv; o = np.argsort(k); cut = np.nonzero(np.diff(k[o]))[0] + 1
        for g in np.split(o, cut):
            u, v = np.meshgrid(np.linspace(-.5, .5, nu[g[0]]), np.linspace(-.5, .5, nv[g[0]])); p, q = u.ravel()[None] * (w[g, None] + 2), v.ravel()[None] * (d[g, None] + 2)
            self.put((x[g, None] + p * c[g, None] - q * s[g, None]).ravel(), (z[g, None] + p * s[g, None] + q * c[g, None]).ravel())


def trees(cells, mask, solid, rng, far_from_line, hills):
    """tree positions from how green and dark the satellite picture is, plus rows along streets"""
    a = np.asarray(Image.open(f'{WORK}/sat.png').convert('RGB')).astype(float); R, G, Bl = a[..., 0], a[..., 1], a[..., 2]; H, W = R.shape
    green = np.clip((340 - R - G - Bl) / 140, 0, 1) * np.clip((G - R + 15) / 22, 0, 1) * (Bl - R < 9)
    def look(x, z):
        i, j = ((x - SAT[0]) / (SAT[2] - SAT[0]) * W).astype(int), ((z - SAT[1]) / (SAT[3] - SAT[1]) * H).astype(int); ok = (i >= 0) & (j >= 0) & (i < W) & (j < H); v = np.zeros(len(x)); v[ok] = green[j[ok], i[ok]]; return v
    out = []
    for z0 in range(Z0, Z1, 2000):                      # canopy: a jittered 9 m grid, thinned by greenness
        gx, gz = np.meshgrid(np.arange(X0, X1, 9.), np.arange(z0, z0 + 2000, 9.)); x, z = (v.ravel() + rng.uniform(-4, 4, v.size) for v in (gx, gz)); t = look(x, z); t = np.where(hills.over(x, z, 6), np.maximum(t, .22), t); k = rng.random(len(x)) < t * .62 * np.maximum(far_from_line(x, z), hills.over(x, z, 6)); x, z, t = x[k], z[k], t[k]; k = mask.free(x, z); out.append(np.column_stack((x[k], z[k], t[k], np.zeros(k.sum()))))
    P, N, C = [], [], []                                # streets: a tree every so often on both kerbs
    for v in cells.values():
        for c, one, p in v:
            if c in (0, 6): continue
            d = np.diff(p, axis=0); L = np.hypot(*d.T)
            for q, e, l in zip(p, d, L):
                if l < 8: continue
                n = int(l // 11)
                if n: f = (np.arange(n) + .5) / n; P.append(q + e * f[:, None]); N.append(np.tile([-e[1] / l, e[0] / l], (n, 1))); C.append(np.full(n, c))
    P, N, C = np.vstack(P), np.vstack(N), np.concatenate(C); half = np.array([0, 9.5, 8.6, 7.6, 6.6, 3.4, 0])[C]
    for side in (-1, 1):
        x, z = (P + N * (side * (half * .86 + rng.uniform(0, 1.2, len(P))))[:, None] + rng.uniform(-1, 1, P.shape)).T; t = look(x, z); k = rng.random(len(x)) < np.where(C <= 4, .30, .15) + t * .55; x, z, t = x[k], z[k], t[k]; k = solid.free(x, z); out.append(np.column_stack((x[k], z[k], t[k], np.ones(k.sum()))))
    T = np.vstack(out); T = T[(T[:, 0] > X0) & (T[:, 0] < X1) & (T[:, 1] > Z0) & (T[:, 1] < Z1)]; return T[rng.permutation(len(T))]


if __name__ == '__main__':
    os.makedirs(f'{OUT}/city', exist_ok=True); net = json.load(open(f'{WORK}/net.json')); look = height_map()
    saved = f'{WORK}/shapes.pkl'                        # reading the raw files is the slow part; delete this file after a new download. A change in this script makes it anew
    if os.path.exists(saved) and os.path.getmtime(saved) > os.path.getmtime(__file__): B, cells = pickle.load(open(saved, 'rb'))[:2]
    else:
        with mp.get_context('spawn').Pool(2) as pool:
            r = pool.map_async(roads, [0]); B = np.vstack(pool.map(boxes, [(0, 2), (1, 2)])); cells = r.get()[0]
        pickle.dump((B, cells), open(saved, 'wb'), 5)
    # the names of the boxes, written by boxes() beside the shapes, so that "areas" can leave the club house and the
    # shops at their own height while the blocks around them take the published one
    if AREAS:
        parts = sorted(glob.glob(f'{WORK}/names.*.npy'))
        NAMES = np.concatenate([np.load(p, allow_pickle=True) for p in parts]) if parts else np.full(len(B), '', dtype=object)
        if len(NAMES) != len(B):                            # a file left from an older run: better none than the wrong ones
            say('the names beside the shapes do not fit them, so areas are applied to every house in them'); NAMES = np.full(len(B), '', dtype=object)
    # inside a hill there is nothing
    hills = Hills(CITY)
    if hills.bytes: B = B[~hills.over(B[:, 0], B[:, 1], 5)]; cells = {k: kept for k, v in cells.items() if (kept := [r for r in v if hills.over(*r[2].T, 3).mean() < .34])}
    say('shapes ready'); rng = np.random.default_rng(4); h = heights(B, look, rng)
    # Where the map has a whole complex but no height for any of it, the 90 m satellite grid smears one number over
    # everything. "areas" in build.json gives those the storeys they are published to have: lat, lon, radius, floors.
    # A radius alone would also lift the club house, the shops and the pump houses that stand among the towers, so:
    #   a fifth number  - the footprint of one of the real blocks; only that size and larger is lifted
    #   "to"            - and no larger than this. A building much bigger than a block is a school, a club house or
    #                     an amenity hall, never a tower of flats, and those are often unnamed in the map, so size is
    #                     the only thing that can tell them apart from the blocks.
    #   "except"        - names of houses inside the area that are not as tall as the rest, left at their own height
    # Putting the club house and the shops here is right, not a workaround: they are in the same published complex.
    if AREAS is None or not AREAS:
        pass
    else:
        for area in AREAS:
            at, floors = (area['at'], area['floors']) if isinstance(area, dict) else (area[:3], area[3])
            la, lo, rad = at
            least = area.get('from', 0) if isinstance(area, dict) else (area[4] if len(area) > 4 else 0)
            most = area.get('to', 1e9) if isinstance(area, dict) else 1e9
            ax, az = (lo - LON0) * KX, -(la - LAT0) * KZ
            near = (np.hypot(B[:, 0] - ax, B[:, 1] - az) < rad) & (B[:, 5] >= least) & (B[:, 5] <= most)
            left = area.get('except') if isinstance(area, dict) else None
            if left and NAMES is not None and len(NAMES) == len(B):
                near &= ~np.isin(NAMES, list(left))
            h[near] = floors * 3.2 + 1
            say('an area given its own storeys', (round(la, 4), round(lo, 4)), f'{rad} m', f'{floors} floors, {floors * 3.2 + 1:.0f} m', f'{least:.0f}-{most if most < 1e8 else 0:.0f} m2', 'houses', int(near.sum()), f'left out {len(left or [])}')
    # one outline this big without a height or storeys is a whole site: a campus, a power station, a school with its grounds
    k = ~((B[:, 5] > SITE) & np.isnan(B[:, 6]) & ~(B[:, 7] > 0) & (B[:, 8] == 0)); B, h = B[k], h[k]
    own = np.ones(len(B), bool)
    if TOWERS: T = np.array(TOWERS); tx, tz = (T[:, 1] - LON0) * KX, -(T[:, 0] - LAT0) * KZ; B = np.vstack((B, np.column_stack((tx, tz, T[:, 2:5], T[:, 2] * T[:, 3], T[:, 5], np.full((len(T), 2), [np.nan, 0]))))); h = np.append(h, T[:, 5]); own = np.ones(len(B), bool)
    for la, lo, rad in MODELS: own &= np.hypot(B[:, 0] - (lo - LON0) * KX, B[:, 1] + (la - LAT0) * KZ) > rad
    B, h = B[own], h[own]
    if HUTS: more, high = huts(B, cells, np.random.default_rng(9)); B, h = np.vstack((B, more)), np.append(h, high)
    say(len(B), 'boxes, heights p50/p90/p99', np.percentile(h, [50, 90, 99]).round(1))
    # nothing may stand on the elevated track or inside a station
    up = [shapely.linestrings(p) for p in net['elevated']]; rails = shapely.multilinestrings(up) if up else shapely.MultiLineString(); zone = shapely.union_all([shapely.buffer(u, 7.5) for u in up] + [shapely.buffer(shapely.linestrings(s), 13, cap_style='flat') for s in net['station_axes']]); shapely.prepare(zone)
    c, s = np.cos(B[:, 4]), np.sin(B[:, 4]); hw, hd = B[:, 2] / 2, B[:, 3] / 2; near = np.nonzero(shapely.dwithin(zone, shapely.points(B[:, 0], B[:, 1]), 90))[0]
    crn = np.stack([np.column_stack((B[near, 0] + i * hw[near] * c[near] - j * hd[near] * s[near], B[near, 1] + i * hw[near] * s[near] + j * hd[near] * c[near])) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 1)
    hit = near[shapely.intersects(zone, shapely.polygons(crn))]; keep = np.ones(len(B), bool); keep[hit] = False; B, h = B[keep], h[keep]; say('cleared from the track', len(hit))
    # small buildings right on an exit are its own stairs and lift, which the 3D view draws itself
    small = B[:, 5] < 1300; keep = np.ones(len(B), bool)
    ways = shapely.get_coordinates(shapely.segmentize(shapely.multilinestrings([shapely.linestrings(p) for p in net['bridges']]), 2.5)) if net['bridges'] else np.zeros((0, 2))    # and nothing small stands in the way of a foot bridge
    for ex, ez in [*net['exits'], *ways.tolist()]:
        i = np.nonzero(small & (np.abs(B[:, 0] - ex) < 60) & (np.abs(B[:, 1] - ez) < 60))[0]; c, s, dx, dz = np.cos(B[i, 4]), np.sin(B[i, 4]), ex - B[i, 0], ez - B[i, 1]; keep[i[(np.abs(dx * c + dz * s) < B[i, 2] / 2 + 2.5) & (np.abs(dz * c - dx * s) < B[i, 3] / 2 + 2.5)]] = False
    say('cleared from exits', int((~keep).sum())); B, h = B[keep], h[keep]
    x, z, w, d, an, A = B.T[:6]; imp = w * d * (h + 6)
    # trees go where there is no building, road or track
    mask = Mask(); mask.boxes(x, z, w, d, an); track = shapely.get_coordinates(shapely.segmentize(rails, 3))
    for o1 in range(-10, 11, 3):
        for o2 in range(-10, 11, 3): mask.put(track[:, 0] + o1, track[:, 1] + o2)
    axes = shapely.union_all([shapely.linestrings(s) for s in net['station_axes']]); hall = shapely.get_coordinates(shapely.segmentize(axes, 3))                  # nor under the edge of a station
    for o1 in range(-15, 16, 3):
        for o2 in range(-15, 16, 3):
            if o1 * o1 + o2 * o2 < 260: mask.put(hall[:, 0] + o1, hall[:, 1] + o2)
    for o1 in range(-4, 5, 2):
        for o2 in range(-4, 5, 2): mask.put(ways[:, 0] + o1, ways[:, 1] + o2)
    solid = Mask(); solid.m = mask.m.copy()             # street trees may stand at the kerb, but not inside a house
    for c0 in range(7):
        ps = [p for v in cells.values() for c1, _, p in v if c1 == c0]; r1 = (9, 8, 7.5, 6.5, 5.5, 2.6, 2)[c0]
        if not ps: continue
        q = shapely.get_coordinates(shapely.segmentize(shapely.linestrings(np.vstack(ps), indices=np.repeat(np.arange(len(ps)), [len(p) for p in ps])), 2.8))
        for o in np.arange(-r1, r1 + .1, 2.6): mask.put(q[:, 0] + o, q[:, 1]); mask.put(q[:, 0], q[:, 1] + o)
    say('map of free ground, taken', round(float(mask.m.mean()), 3)); sheet = Image.new('1', (mask.w, mask.h)); pen = ImageDraw.Draw(sheet)
    for g in shapely.get_parts(shapely.intersection(shapely.transform(shapely.from_wkb(pq.read_table(f'{WORK}/ov/wide_water.parquet', columns=['geometry'])['geometry'].to_numpy(zero_copy_only=False)), to_m), shapely.box(X0, Z0, X1, Z1))):
        if shapely.get_type_id(g) != 3 or g.is_empty: continue
        for ring, wet in ((g.exterior, 1), *((r, 0) for r in g.interiors)): pen.polygon([((x_ - X0) / mask.S, (z_ - Z0) / mask.S) for x_, z_ in ring.coords], fill=wet)
    sea = np.asarray(sheet).astype(np.uint8); mask.m |= sea; solid.m |= sea; say('with water', round(float(mask.m.mean()), 3))
    line = rails if up else shapely.points(0, 0); gx, gz = np.meshgrid(np.arange(X0, X1 + 1, 500.), np.arange(Z0, Z1 + 1, 500.)); dl = shapely.distance(line, shapely.points(gx.ravel(), gz.ravel())).reshape(gx.shape)
    near_line = lambda x, z: np.interp(dl[np.clip(((z - Z0) / 500).round().astype(int), 0, dl.shape[0] - 1), np.clip(((x - X0) / 500).round().astype(int), 0, dl.shape[1] - 1)], [0, 3000, 7000], [1, .8, .3])
    T = trees(cells, mask, solid, rng, near_line, hills); say('trees', len(T))
    street, t = T[:, 3] > 0, T[:, 2]; k = rng.random(len(T)); kind = np.select([k < .42, k < .61, k < .77, k < .84, k < .875, k < .91], [0, 1, 2, 3, 4, 5], 6)  # round, umbrella, tall, palm, red, pink, bush
    if abs(LAT0) > 36: kind = np.array([0, 0, 2, 2, 0, 0, 6])[kind]             # palms, umbrellas and trees in red and pink flower only grow where it is warm
    wild = hills.over(T[:, 0], T[:, 1], 6); kind = np.where(wild, np.where(k < .55, 6, 0), kind)      # on a hill grow bushes and small round trees
    size = np.select([wild, kind == 0, kind == 1, kind == 2, kind == 3, kind == 6], [rng.uniform(3, 6.5, len(T)), rng.uniform(7, 13, len(T)), rng.uniform(10, 17, len(T)), rng.uniform(12, 20, len(T)), rng.uniform(10, 16, len(T)), rng.uniform(3, 6, len(T))], rng.uniform(7, 11, len(T))) * np.where(street, .85, 1)
    tix, tiz = np.floor(T[:, 0] / CELL).astype(int), np.floor(T[:, 1] / CELL).astype(int); trec = np.column_stack((np.floor((T[:, 0] - tix * CELL) * .256), np.floor((T[:, 1] - tiz * CELL) * .256), kind * 32 + np.clip((size - 3) / .57, 0, 31).astype(int))).astype(np.uint8); o = np.lexsort((tiz, tix)); trec, tk = trec[o], (tix * 1000 + tiz)[o];
    tu, tf, tc = np.unique(tk, return_index=True, return_counts=True)
    # no train may run through the crown of a tree: beside the track a tree is narrow enough to stay clear of it, or low enough to stay under it. Looked at where the 3D view will put it
    nr = np.arange(len(trec)) - np.repeat(tf, tc); r = (nr * 73 + trec[:, 0]) & 255; px, pz = tix[o] * CELL + (trec[:, 0] + (r & 7) / 8) * 3.90625, tiz[o] * CELL + (trec[:, 1] + (r >> 3 & 7) / 8) * 3.90625
    lines_ = shapely.union_all(up); shapely.prepare(lines_); foot = shapely.multipoints(ways if len(ways) else [(1e7, 1e7)]); shapely.prepare(foot); pts = shapely.points(px, pz); i = np.nonzero(shapely.dwithin(lines_, pts, 28) | shapely.dwithin(foot, pts, 12))[0]; room = np.maximum(np.minimum(np.minimum(shapely.distance(lines_, pts[i]) - 7, shapely.distance(axes, pts[i]) - 11), shapely.distance(foot, pts[i]) - 2.5), 0); kd = trec[i, 2] >> 5; tall = 3 + (trec[i, 2] & 31) * .57
    fit = np.maximum(np.minimum(tall, room / (np.array([1.08, 1.55, .62, .98, 1.4, 1.15, 1.7])[kd] * .54)), np.minimum(tall, 7)); say('trees kept clear of the trains', int((fit < tall - .1).sum())); trec[i, 2] = kd * 32 + np.clip((fit - 3) / .57 + 1e-6, 0, 31).astype(int)
    tw = {k: (f, n) for k, f, n in zip(tu.tolist(), tf.tolist(), tc.tolist())}
    ix, iz = np.floor(x / CELL).astype(int), np.floor(z / CELL).astype(int); order = np.lexsort((-imp, iz, ix)); x, z, w, d, an, h, imp, ix, iz = (v[order] for v in (x, z, w, d, an, h, imp, ix, iz))
    fx, fz = np.clip(np.round((x - ix * CELL) * 4), 0, 4095).astype(int), np.clip(np.round((z - iz * CELL) * 4), 0, 4095).astype(int)
    rec = np.column_stack((fx & 255, fx >> 8 | (fz & 15) << 4, fz >> 4, q_size(w), q_size(d), q_ang(an), q_high(h))).astype(np.uint8)
    key = ix * 1000 + iz; uq, first, cnt = np.unique(key, return_index=True, return_counts=True); where = {(k // 1000 if k % 1000 < 500 else k // 1000 + 1, k % 1000 if k % 1000 < 500 else k % 1000 - 1000): (f, n) for k, f, n in zip(uq.tolist(), first.tolist(), cnt.tolist())}
    names, sizes, nroad = [], [], 0
    for bx in range(X0 // BLOCK, X1 // BLOCK):
        for bz in range(Z0 // BLOCK, Z1 // BLOCK):
            head, body = [], b''
            for j in (0, 1):
                for i in (0, 1):
                    k = (bx * 2 + i, bz * 2 + j); f, n = where.get(k, (0, 0)); R = b''
                    rs = cells.get(k, []); ox, oz = k[0] * CELL, k[1] * CELL
                    for c1, w1, p in rs:
                        a = np.round(p - (ox, oz)).astype(int); st = np.diff(a, axis=0)
                        if len(a) < 2 or np.abs(st).max() > 127 or a[0].min() < -300: continue
                        R += struct.pack('<BBhh', c1 | (128 if w1 else 0), len(a), *a[0].tolist()) + st.astype(np.int8).tobytes(); nroad += 1
                    a, m = tw.get(k[0] * 1000 + k[1], (0, 0)); m = min(m, 6500); head += [n, len(R), m]; body += rec[f:f + n].tobytes() + R + trec[a:a + m].tobytes()
            if not len(body): continue
            name = f'{bx}_{bz}'; names.append(name); data = struct.pack('<12I', *head) + body; sizes.append(len(data))
            open(f'{OUT}/city/{name}.bin', 'wb').write(data)
    say(len(names), 'blocks', round(sum(sizes) / 1e6, 1), 'MB, middle/largest KB', int(np.median(sizes) / 1e3), max(sizes) // 1000, 'roads', nroad)
    # far view: only the largest, in the same cell order
    cut = np.sort(imp)[-min(FAR_BUILDINGS, len(imp))]; m = imp >= cut; far = far_file(np.round(x[m]), np.round(z[m]), np.column_stack((q_size(w[m]), q_size(d[m]), q_ang(an[m]), q_high(h[m]))))
    rd = main_roads(CITY, WORK)[0]
    G = 200; nx, nz = (X1 - X0) // G, (Z1 - Z0) // G; cov = np.zeros((nz, nx)); np.add.at(cov, (np.clip(((z - Z0) / G).astype(int), 0, nz - 1), np.clip(((x - X0) / G).astype(int), 0, nx - 1)), w * d); cov = np.clip(cov / (G * G) * 2.2, 0, 1)
    open(f'{OUT}/far.bin', 'wb').write(far); open(f'{OUT}/roads.bin', 'wb').write(rd.tobytes())
    base = json.dumps(dict(blocks=names, density=dict(x0=X0, z0=Z0, size=G, nx=nx, nz=nz, d=base64.b64encode((cov * 255).astype(np.uint8).tobytes()).decode())), separators=(',', ':')); open(f'{OUT}/base.json', 'w').write(base)
    say('far view', m.sum(), 'buildings, main road numbers', len(rd), 'file KB', os.path.getsize(f'{OUT}/base.json') // 1000)
