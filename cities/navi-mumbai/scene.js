import { makeCar } from '../../src/engine/vehicles/cars.js';
import { everyday, makeCityBus } from '../../src/engine/vehicles/liveries.js';
import { makeRickshaw } from '../../src/engine/vehicles/rickshaws.js';
import { plainScene } from '../../src/plain/scene.js';
import { NAVI_MUMBAI } from './landmarks/index.js';
import towers from './towers.json';

// painted after photos of the real NMMT buses (yellow and blue) and the autos and taxis that wait outside every station
const BOARDS = [
    '11 वाशी VASHI',
    '42 नेरूळ NERUL',
    '53 बेलापूर BELAPUR',
    '62 खारघर KHARGHAR',
    '88 ऐरोली AIROLI',
    '20 कोपर खैरणे KOPAR KHAIRANE',
  ],
  NMMT = '#e8b21c',
  nmt = { boards: BOARDS, name: 'एन.एम.एम.टी. NMMT', number: 'MH 43 BX 1190' },
  low = makeCityBus({
    ...nmt,
    length: 11.4,
    roof: [0.9, 0.91, 0.9],
    bands: [
      [1.9, 2.42, '#1c4f9c'],
      [0.32, 0.5, '#1c4f9c'],
    ],
    words: [
      ['NMMT', -2.2, 0.86, 0.3, '#14315e', 2],
      ['नवी मुंबई', 1.4, 0.74, 0.3, '#14315e', 1.6],
    ],
  }),
  midi = makeCityBus({
    ...nmt,
    kind: 'plain',
    number: 'MH 43 CV 2284',
    length: 8.6,
    height: 2.95,
    bands: [[0.32, 0.54, '#1c4f9c']],
    words: [['NMMT', 0.4, 0.84, 0.28, '#14315e', 2.2]],
  });

const TAXI = { plate: 'MH 43 AT 5527', plateColour: '#f2b807' };
const auto = (words, plate) => () =>
  makeRickshaw({ colours: { body: '#141414', hood: '#15140f', band: '#cc9d2c', mask: '#cc9d2c' }, words, plate });

/** What only the 3D view needs. It is loaded after the planner: see cities/README.md */
export default plainScene({
  towers,
  boards: BOARDS,
  landmarks: NAVI_MUMBAI,
  vehicles: {
    mix: { two: 30, car: 44, rickshaw: 15, bus: 7, van: 4 },
    types: [
      { role: 'bus', share: 62, make: low, paints: [NMMT] },
      { role: 'bus', share: 38, make: midi, paints: ['#e2a91a'] },
      { role: 'rickshaw', share: 60, make: auto('नवी मुंबई', 'MH 43 FA 8113'), paints: ['#ffffff'] },
      { role: 'rickshaw', share: 40, make: auto('मीटर', 'MH 43 BX 4420'), paints: ['#ffffff'] },
      {
        role: 'taxi',
        share: 55,
        make: () => makeCar('hatchback', { ...TAXI, roof: [0.6, 0.4, 0.06], isTaxi: true }),
        paints: ['#141414'],
      },
      {
        role: 'taxi',
        share: 45,
        make: () => makeCar('sedan', { ...TAXI, roof: [0.6, 0.4, 0.06], isTaxi: true }),
        paints: ['#f2f2ee'],
      },
      ...everyday({ plates: ['MH 43 EK 3186', 'MH 46 AG 9042', 'MH 43 BY 7715'], van: 'नवी मुंबई' }),
    ],
  },
});
