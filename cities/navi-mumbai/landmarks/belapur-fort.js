import { BATTLEMENTS } from '../../../src/engine/city/walls.js';
import { rectangle } from '../../../src/engine/city/landmark-parts.js';

/**
 * Belapur Fort, on the hill above the creek at 19.0117, 73.0360. A Siddi fort of the 16th century and the oldest
 * thing in the city: a stone curtain wall round the top of a hill, with a gate, round bastions at the corners and
 * battlements along the top. Ruined now, so the wall is low and the north side is broken away.
 * Metres, x east, z south, from the middle of the fort.
 */

const STONE = [0.63, 0.6, 0.54],
  STONE_DARK = [0.49, 0.46, 0.41],
  TOP = 6.5;

export const FORT = [
  {
    name: 'Belapur Fort',
    x: 1695,
    z: 2114,
    angle: 0.4,
    room: [210, 190],
    isClear: true,
    boxes: [
      [0, 0, 165, 150, TOP],
      [0, 0, 28, 28, TOP + 5],
    ],
    make: (b) => {
      const W = 82,
        D = 75;
      // the curtain wall, on the three sides that still stand
      b.walls(rectangle(W * 2, D * 2), 0, TOP, STONE, { wall: BATTLEMENTS, bay: 1.6 });
      // round bastions at the two southern corners, and one at the north
      for (const x of [-W, W])
        b.round(
          [
            [10, 0],
            [10, TOP + 3.5],
            [8, TOP + 4.5],
          ],
          [x, 0, D],
          STONE_DARK,
          { sides: 12 },
        );
      b.round(
        [
          [9, 0],
          [9, TOP + 2.5],
        ],
        [0, 0, -D],
        STONE_DARK,
        { sides: 10 },
      );
      // the gate: two posts and a lintel, facing the creek
      for (const x of [-9, 9]) b.box([5, TOP + 3, 7], [x, 0, D], STONE_DARK);
      b.box([26, 2.4, 6], [0, TOP + 0.8, D], STONE_DARK);
      // the fort stands on a hill: a low platform under it, so it is not level with the houses
      b.walls(rectangle((W + 26) * 2, (D + 24) * 2), -2.2, 2.4, [0.42, 0.44, 0.38], { bay: 6 });
    },
  },
];
