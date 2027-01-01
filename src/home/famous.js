/**
 * The building that stands for a city on the first page. size: how wide or high it is, in degrees of latitude, turn: so that its front looks to
 * the south, where one looks from. yaw: another side to look from, label: where its name stands, if not below, hides: what would stand before it. aside: how far it stands from its city, [east, south]. The models come from tools/build_miniatures.js
 */
export const FAMOUS = {
  delhi: { size: 1.75, turn: 0, label: 'right', hides: ['jaipur'], name: { en: 'India Gate', hi: 'इंडिया गेट' } },
  jaipur: { size: 1.55, turn: 0, label: 'left', name: { en: 'Hawa Mahal', hi: 'हवा महल' } },
  ahmedabad: { size: 2.2, turn: 0, label: 'left', hides: ['mumbai'], name: { en: 'Jama Masjid', hi: 'जामा मस्जिद' } },
  kolkata: { size: 3.6, turn: 0, yaw: -0.05, name: { en: 'Howrah Bridge', hi: 'हावड़ा ब्रिज' } },
  mumbai: {
    size: 1.55,
    turn: 0,
    label: 'left',
    aside: [-0.15, -0.1],
    hides: ['pune'],
    name: { en: 'Gateway of India', hi: 'गेटवे ऑफ़ इंडिया' },
  },
  hyderabad: { size: 1.75, turn: 0, label: 'right', hides: ['bangalore'], name: { en: 'Charminar', hi: 'चारमीनार' } },
  // so close to Mumbai that both stand a little aside
  pune: {
    size: 1.25,
    turn: 0,
    aside: [0.75, 0.4],
    hides: ['bangalore', 'hyderabad'],
    name: { en: 'Shaniwar Wada', hi: 'शनिवार वाड़ा' },
  },
  bangalore: { size: 2.2, turn: 0, label: 'right', name: { en: 'Vidhana Soudha', hi: 'विधान सौध' } },
  // close to Mumbai as well, so it stands a little aside. Its label goes to the left, clear of
  // Pune's building to the right, and Mumbai's stands off so the stadium is not half behind it.
  'navi-mumbai': {
    size: 1.35,
    turn: 0,
    label: 'left',
    aside: [-0.95, 0.5],
    hides: ['mumbai'],
    name: { en: 'DY Patil Stadium', hi: 'डी. वाय. पाटील स्टेडियम' },
  },
};
