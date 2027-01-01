/**
 * One famous building of every city, small, for the first page -> public/data/india/landmarks.bin
 *
 *   node --import ./tests/setup.js tools/build_miniatures.js
 *
 * The models are those of the cities. What is too fine to be seen on the map is left out.
 */
import { mkdirSync, writeFileSync } from 'node:fs';
import { packBytes, packCorners, packShorts } from './columns.js';
import { STONE, makeBuilder } from '../src/engine/city/landmark-builder.js';
import { VIDHANA_SOUDHA } from '../cities/bangalore/landmarks/places.js';
import { makeVidhanaSoudha } from '../cities/bangalore/landmarks/vidhana-soudha.js';
import { OLD_CITY as AHMEDABAD } from '../cities/ahmedabad/landmarks/old-city.js';
import { LUTYENS } from '../cities/delhi/landmarks/lutyens.js';
import { OLD_CITY as HYDERABAD } from '../cities/hyderabad/landmarks/old-city.js';
import { OLD_CITY as JAIPUR } from '../cities/jaipur/landmarks/old-city.js';
import { RIVER as HOOGHLY } from '../cities/kolkata/landmarks/bridges.js';
import { FORT } from '../cities/mumbai/landmarks/fort.js';
import { STADIUM as NAVI_MUMBAI } from '../cities/navi-mumbai/landmarks/dy-patil.js';
import { WADA } from '../cities/pune/landmarks/wada.js';

const all = (list) => list.filter(({ make }) => make),
  // reach: metres from the middle that belong to it. fine: metres, smaller triangles are left out
  MODELS = {
    delhi: { from: LUTYENS, index: 4, reach: 45, fine: 0.35 },
    mumbai: { from: FORT, index: 0, reach: 40, fine: 0.12 },
    hyderabad: { from: HYDERABAD, index: 2, reach: 26, fine: 0.25 },
    jaipur: { from: JAIPUR, index: 0, reach: 40, fine: 0.25 },
    kolkata: {
      from: HOOGHLY,
      index: 0,
      reach: 372,
      fine: 0.25,
      at: { x: -1758.55, z: -1383.3, angle: Math.atan2(168.6, 642.1) },
    },
    ahmedabad: { from: AHMEDABAD, index: 0, reach: 75, fine: 0.3 },
    // the Delhi Gate, which looks to the north, between its two bastions
    pune: { from: [WADA], index: 0, reach: 16.2, fine: 0.15, at: { x: 85.2, z: 146, angle: Math.PI } },
    bangalore: { make: makeVidhanaSoudha, angle: VIDHANA_SOUDHA.angle, reach: 140, fine: 0.4 },
    // the stadium reads best whole, from above one corner
    'navi-mumbai': { from: NAVI_MUMBAI, index: 0, reach: 150, fine: 0.6, at: { x: 716, z: -1251, angle: -0.16 } },
  };

const bake = ({ from, index, make, reach, fine, at, angle }) => {
  let geometry,
    middle = { x: 0, z: 0, angle: 0 };
  if (make) geometry = make();
  else {
    const item = all(from)[index],
      b = makeBuilder(STONE);
    middle = at ?? { angle: 0, ...item };
    b.moveTo(item.x, item.z, item.angle, item.up);
    item.make(b);
    geometry = b.finish();
  }
  const { position, normal, aColour, aWindows } = geometry.attributes;
  if (make) {
    geometry.computeBoundingBox();
    const { min, max } = geometry.boundingBox;
    Object.assign(middle, { x: (min.x + max.x) / 2, z: (min.z + max.z) / 2, angle });
  }
  const [cosine, sine] = [Math.cos(middle.angle), Math.sin(middle.angle)],
    turn = (x, z) => [x * cosine + z * sine, z * cosine - x * sine];
  const vertices = new Map(),
    rows = [],
    indices = [];
  for (let t = 0; t < position.count; t += 3) {
    const corners = [0, 1, 2].map((i) => {
      const [x, z] = turn(position.getX(t + i) - middle.x, position.getZ(t + i) - middle.z);
      return [x, position.getY(t + i), z];
    });
    if (corners.some(([x, , z]) => Math.hypot(x, z) > reach)) continue;
    const sides = [0, 1, 2].map((i) => Math.hypot(...corners[i].map((value, j) => value - corners[(i + 1) % 3][j])));
    const s = (sides[0] + sides[1] + sides[2]) / 2,
      area = Math.sqrt(Math.max(0, s * (s - sides[0]) * (s - sides[1]) * (s - sides[2])));
    if ((2 * area) / Math.max(...sides, 1e-6) < fine) continue; // how thick it is
    corners.forEach((corner, i) => {
      const [nx, nz] = turn(normal.getX(t + i), normal.getZ(t + i)),
        row = [
          ...corner,
          ...[nx, normal.getY(t + i), nz].map((value) => Math.round(value * 127)),
          ...[aColour.getX(t + i), aColour.getY(t + i), aColour.getZ(t + i)].map((value) =>
            Math.round(Math.sqrt(Math.min(1, value)) * 255),
          ),
          Math.round(aColour.getW(t + i)),
          aWindows.getX(t + i),
          aWindows.getY(t + i),
        ],
        key = row.map((value) => Math.round(value * 50)).join();
      if (!vertices.has(key)) vertices.set(key, rows.push(row) - 1);
      indices.push(vertices.get(key));
    });
  }
  return { rows, indices };
};

const parts = [],
  about = {};
let size = 0;
const add = (bytes) => {
  parts.push(bytes);
  size += bytes.length;
};
for (const [city, model] of Object.entries(MODELS)) {
  const { rows, indices } = bake(model),
    box = [0, 1, 2].map((i) => rows.reduce(([a, b], row) => [Math.min(a, row[i]), Math.max(b, row[i])], [Infinity, -Infinity])),
    most = Math.max(...box.flat().map(Math.abs)),
    count = rows.length;
  about[city] = {
    ...{ count, corners: indices.length, metres: most, from: size },
    box: box.map((pair) => pair.map((value) => +value.toFixed(1))),
  };
  // in the order in which modelShape of src/home/scene.js reads them: places, normals, colours, windows, triangles
  const numbers = (from, to, change = (value) => value) => rows.flatMap((row) => row.slice(from, to).map(change));
  const windows = numbers(10, 12, (value) => Math.round(Math.max(0, Math.min(1000, value)) * 64));
  add(packShorts(numbers(0, 3, (value) => Math.round((value / most) * 32767)), 3)); // prettier-ignore
  add(packBytes(numbers(3, 6), 3));
  add(packBytes(numbers(6, 10), 4));
  add(packShorts(windows, 2));
  add(packCorners(indices));
  console.log(city, indices.length / 3, 'triangles', count, 'corners', JSON.stringify(about[city].box));
}
const text = Buffer.from(JSON.stringify(about)),
  head = Buffer.alloc(Math.ceil((text.length + 4) / 4) * 4, ' ');
head.writeUInt32LE(head.length - 4, 0);
text.copy(head, 4);
mkdirSync('public/data/india', { recursive: true });
writeFileSync('public/data/india/landmarks.bin', Buffer.concat([head, ...parts]));
console.log(Math.round((head.length + size) / 1024), 'KB');
