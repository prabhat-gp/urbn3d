/**
 * A planned city: wide clean concrete, fresh paint, glass offices in Belapur and Seawoods, red-tile roofs in the gaothans (Kharghar,
 * Nerul, Vashi, Turbhe villages) that the sectors were built around. Greener and tidier than old Mumbai, and much of its edge is creek
 * and mangrove, not open sea. See src/engine/city/look.js
 */
export const LOOK = {
  // CIDCO built most of this city from one mould: pale grey concrete and off-white plaster, block after
  // block, sector after sector. That is the first half of the list and it should dominate, because a view
  // of Navi Mumbai is mostly that. The rest is what breaks it up, in the order it appears in the city:
  // the cream and yellow of the older CIDCO buildings, the newer towers' paint (many are cream or tan,
  // some teal and blue), and at the end a thin slice of the gaothans, where the houses are older.
  walls: [
    [0.3, [0.86, 0.86, 0.84]],
    [0.52, [0.91, 0.9, 0.87]],
    [0.64, [0.83, 0.82, 0.79]],
    [0.74, [0.92, 0.87, 0.73]],
    [0.81, [0.87, 0.78, 0.65]],
    [0.87, [0.76, 0.82, 0.85]],
    [0.93, [0.8, 0.86, 0.79]],
    [0.97, [0.85, 0.7, 0.58]],
    [1, [0.78, 0.6, 0.5]],
  ],
  // Concrete slabs, and the white lime wash CIDCO used on the oldest blocks, which reads brighter than
  // the walls under the sun. The red-brown is the Mangalore tile of the gaothan roofs and of a few older
  // buildings; the blue-grey is the newer metal sheet.
  roofs: [
    [0.36, [0.6, 0.59, 0.57]],
    [0.62, [0.7, 0.68, 0.65]],
    [0.8, [0.8, 0.79, 0.76]],
    [0.86, [0.95, 0.95, 0.94]],
    [0.92, [0.52, 0.4, 0.34]],
    [0.97, [0.46, 0.58, 0.68]],
    [1, [0.88, 0.88, 0.87]],
  ],
  sheds: [
    [0.5, [0.76, 0.78, 0.8]],
    [0.72, [0.45, 0.58, 0.7]],
    [1, [0.58, 0.45, 0.39]],
  ],
  // The gaothans keep the tiled roof much more often than anywhere else in the city
  huts: [
    [0.3, [0.25, 0.44, 0.66]],
    [0.56, [0.63, 0.64, 0.63]],
    [0.8, [0.58, 0.42, 0.34]],
    [0.92, [0.36, 0.37, 0.38]],
    [1, [0.47, 0.66, 0.75]],
  ],
  tiled: [0.68, 0.83],
  large: [[0.26, 5], [0.44, 6], [0.56, 7], [0.86, 4], [1, 2]], // prettier-ignore
  middle: [[0.28, 2], [0.46, 3], [0.78, 4], [0.9, 5], [1, 6]], // prettier-ignore
  high: [[0.5, 6], [0.8, 5], [0.88, 8], [0.95, 9], [1, 6]], // prettier-ignore
  ground: [1.02, 0.99, 0.96],
  grass: [0.86, 1.04, 0.84],
  urban: 0.42,
  grassy: -0.12,
  leaves: [0.82, 1.05, 0.9],
  // the creeks and the harbour, which are a large part of this city's edge
  water: [1.68, 1.42, 1.08],
  weeds: 0.35,
  painted: [0.93, 0.99, 1.06],
  haze: { colour: '#ccd3d6', share: 0.42, thick: 1.2 },
};
