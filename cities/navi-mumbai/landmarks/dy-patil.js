import { ARCHES } from '../../../src/engine/city/landmark-builder.js';
import { stadium, floodlights, MARBLE, LAWN } from '../../../src/engine/city/landmark-parts.js';

/**
 * Dr. D. Y. Patil Sports Stadium, Nerul: the ground Navi Mumbai knows best. A cricket and football oval with a
 * ring of leaning columns and white fabric pulled in folds across it, painted after photos of the real one.
 * Metres, x east, z south, from its middle at 19.0421, 73.0267.
 */
const FIELD = [196, 138],
  HEIGHT = 26;

export const STADIUM = [
  {
    name: 'Dr. DY Patil Sports Stadium',
    x: 716,
    z: -1251,
    angle: -0.16,
    room: [250, 210],
    isClear: true,
    boxes: [
      [0, 0, 214, 156, HEIGHT],
      [0, 0, 60, 40, HEIGHT + 18],
    ],
    make: (b) => {
      stadium(b, {
        field: FIELD,
        outside: [FIELD[0] * 1.16, FIELD[1] * 1.2],
        height: HEIGHT,
        seats: [
          [0.24, 0.42, 0.6],
          [0.92, 0.94, 0.95],
          [0.86, 0.87, 0.86],
        ],
        colour: MARBLE,
        wall: ARCHES,
        grass: LAWN,
        tiers: 2,
        pitch: [0.62, 0.55, 0.32],
        roof: { colour: [0.93, 0.94, 0.95], reach: 0.68, rise: 12, parts: [[0, 1]] },
      });
      floodlights(b, [FIELD[0] * 1.02, FIELD[1] * 1.06], HEIGHT + 4, 2);
    },
  },
];

export default STADIUM;
