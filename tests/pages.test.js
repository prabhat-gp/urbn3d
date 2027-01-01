import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { test } from 'node:test';
import { FAMOUS } from '../src/home/famous.js';
import { lightAt, sunAt } from '../src/home/light.js';
import { CITIES, cityPage, homePage, siteMap } from '../src/home/pages.js';

const SITE = 'https://example.org',
  home = homePage(readFileSync('index.html', 'utf8'), SITE),
  page = readFileSync('city.html', 'utf8'),
  readHead = (name) => {
    const data = readFileSync(`public/data/india/${name}`);
    return JSON.parse(data.toString('utf8', 4, 4 + data.readUInt32LE(0)));
  };

test('the first page links to every city, and every Indian city has its name on the map and its words', () => {
  for (const { id, isIndian } of CITIES) assert.equal(home.split(`href="./${id}"`).length - 1, isIndian ? 3 : 1, id);
});
test('every Indian city stands on the land, and a famous building has a model', () => {
  const { west, east, north, south, heights } = readHead('land.bin'),
    models = readHead('landmarks.bin');
  for (const { id, lat, lon, isIndian } of CITIES) {
    if (!isIndian) continue;
    assert.ok(lon > west && lon < east && lat < north && lat > south && heights[id] > 0, `${id}: run tools/build_india.py again`);
    if (FAMOUS[id]) assert.ok(models[id]?.count, `${id}: run tools/build_miniatures.js again`);
  }
});
test('the sun over India rises and sets at the right time', () => {
  const highAt = (hour) => sunAt(Date.UTC(2026, 11, 28) + (hour - 5.5) * 36e5)[1];
  assert.ok(highAt(6) < 0 && highAt(7) > 0, 'sunrise');
  assert.ok(highAt(17) > 0 && highAt(18) < 0, 'sunset');
  assert.ok(Math.abs(highAt(12) - Math.sin((44.7 * Math.PI) / 180)) < 0.03, 'noon');
  assert.equal(lightAt(Date.UTC(2026, 11, 28, 18)).night, 1);
});
test('every city has a page of its own', () => {
  for (const { id, name } of CITIES) {
    const html = cityPage(page, id, SITE);
    assert.ok(html.includes(`<title>${name.en} in 3D</title>`), id);
    assert.ok(html.includes(`<link rel="canonical" href="${SITE}/${id}" />`), id);
    assert.ok(siteMap(SITE).includes(`<loc>${SITE}/${id}</loc>`), id);
  }
});
test('the first page is complete in Hindi', () => {
  const missing = CITIES.filter(({ isIndian, name }) => isIndian && !name.hi).map(({ id }) => id);
  assert.deepEqual(missing, []);
});
test('a shared link has its picture', () => {
  const pages = [home, ...CITIES.filter(({ isIndian }) => isIndian).map(({ id }) => cityPage(page, id, SITE))];
  for (const html of pages) {
    const [, picture] = html.match(/og:image" content="[^"]*\/share\/([\w-]+)\.jpg"/) ?? [];
    assert.ok(picture && existsSync(`public/share/${picture}.jpg`), html.match(/<title>.*<\/title>/)[0]);
  }
});
