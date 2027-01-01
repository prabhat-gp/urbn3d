/* What the trip planner and the drawing of the line need to know about the metro of Navi Mumbai, besides public/data/navi-mumbai/net.json */

// as reported on 10 June 2026, when the Maharashtra cabinet approved both: Line 1A, the 3.02 km
// extension from CBD Belapur to Sagar Sangam, and Line 2, Pendhar to the airport
const NEWS = {
  line2:
    'The cabinet approved Line 2 in June 2026: Pendhar to Terminal 4 of the international airport at Ulwe, 14.07 km with 11 stations, full operations targeted for 2031-32.',
  line1a:
    'Line 1A was approved at the same time: a 3.02 km extension from CBD Belapur to Sagar Sangam, with two stations, meeting the proposed Mumbai Metro Gold Line 8.',
};
const CIDCO = ['CIDCO budget 2026-27', 'https://cidco.maharashtra.gov.in/'];
const SOURCES = {
  line2: [CIDCO, ['Navi Mumbai Metro', 'https://en.wikipedia.org/wiki/Navi_Mumbai_Metro']],
  line1a: [CIDCO, ['Line 1 (Navi Mumbai Metro)', 'https://en.wikipedia.org/wiki/Line_1_(Navi_Mumbai_Metro)']],
};

export const METRO = {
  lineNames: { N1: 'Line 1', N1A: 'Line 1A', N2: 'Line 2' },
  lineLetters: { N1: '1', N1A: '1A', N2: '2' },
  trackLetters: {},
  fronts: { N1: ['round', 0] },
  quickPicks: ['CBDB', 'PEND', 'CENT'],
  wellKnown: ['CBDB', 'PEND', 'CENT', 'UTSA', 'PETH', 'BELP', 'KHAR', 'RBIC'],
  popular: ['CBDB', 'PEND', 'CENT', 'UTSA', 'PETH', 'BELP'],
  sample: { from: 'CBD Belapur', to: 'Pendhar', text: 'CBD Belapur to Pendhar, door to door' },
  middle: { x: 4700, z: -1600 },
  named: ['CBDB', 'PEND', 'CENT', 'UTSA', 'PETH', 'BELP', 'KHAR', 'KEND'],
  namedWhenLarge: ['CBDB', 'PEND', 'CENT', 'UTSA', 'PETH', 'BELP', 'KHAR', 'KEND', 'RBIC'],
  cardDiscount: { busy: 0, quiet: 0 },
  openNote: '{n} stations are open.',
  future: { years: [0, 2031], news: NEWS, sources: SOURCES },
};
