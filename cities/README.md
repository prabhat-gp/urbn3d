# Cities

`src/` can draw any city. What belongs to one is here in `cities/NAME/`, and its data in `public/data/NAME/`.

## A new city

```bash
npm run city -- Pune
```

This writes a small folder that works at once, with plain houses and vehicles. The rest is up to you, in any order. What each file is for:

| File          | What it holds                                                                                                |
| ------------- | ------------------------------------------------------------------------------------------------------------ |
| `city.json`   | Name, middle, metres in a degree, and `squares`: west, north, width and height in km. Its country, see below |
| `build.json`  | For the scripts: lines with their times, fares, places people search for. Run the command again after it     |
| `index.js`    | For the planner and the panel. It loads first, so no models here                                             |
| `scene.js`    | For the 3D view                                                                                              |
| `metro.json`  | How lines and stations are shown: letters, first suggestions, the sample trip                                |
| `sights.json` | The tour: `x`, `z`, distance `d`, tilt `p` and direction `a` of the camera                                   |
| `towers.json` | The highest towers with their outlines, made by `build_towers.py`                                            |

Places are in metres from the middle: x to the east, z to the south. With `npm run dev`, `metroWorld.view` in the console of the browser says where the camera looks.

**The times and fares in `build.json` are examples.** Put in the published ones before you show a city to anyone: `first` and `last` train,
`every`: minutes between trains in rush hours and outside, and `fares`: up to how many km, and the price. Where a weekend is different, add
`"saturday"` or `"sunday"` to the line, with what changes: `{ "first": "9:00" }`, or `null` for a day without trains.
Where the two ends of a line differ, write both: `"last": ["22:30", "23:40"]`, from the first station of its first relation and from the last one.
`minutes` is how long a train takes from one end to the other, where that is published. Without it, the speed is an estimate.

Without a metro there are no lines in `build.json`, and the app opens without the trip planner.

A line that rests in the middle of the day has a `pause`: `["10:18", "16:06"]`. Where the price depends on the number of stations and not on
the distance, add `"faresBy": "stations"` and write stations instead of km in `fares`.

## Its country

These keys of `city.json` are filled in by the command. Without them it is India.

| Key             | What it does                                                                                          |
| --------------- | ----------------------------------------------------------------------------------------------------- |
| `country`       | Two letters, such as `DK`. Autos, sarees and kurtas are only seen in South Asia                       |
| `timeZone`      | Such as `Europe/Copenhagen`: the clock, the light and the trains                                      |
| `drivesOnRight` | The side of traffic, bus stops, signals and the doors of buses                                        |
| `currency`      | The sign before prices, such as `€`. Not filled in outside India: add it once the fares are real ones |

## What makes it look like itself

Look at `hyderabad/` and `mumbai/` for complete ones.

| In `index.js`        | What it does                                                                                                  |
| -------------------- | ------------------------------------------------------------------------------------------------------------- |
| `look`               | Colours of walls, roofs, ground, trees, water and haze. All there are, with notes: `src/engine/city/look.js`  |
| `look.urban`         | From 0 to 1: how much of the ground between houses is paved                                                   |
| `look.grassy`        | From -0.3 to 0.3: less or more grass                                                                          |
| `look.weeds`         | From 0 to 1: how much green grows on lakes. 0 for the sea                                                     |
| `look.quarter`       | An old town: `areas` as x, z, width, depth, angle, a `facade` (`haveli`, `wood`, `colonial`), and its colours |
| `shops`, `busStop`   | Signs over the shops with their font, colours of the shelters                                                 |
| `lamps`              | Strings of lights along a shore or an avenue: `{ every, colour, points }`                                     |
| `languages`, `words` | Languages of the app. `src/i18n/city-words.js` puts the name of the city into the texts                       |
| `places`             | Names of places in other languages, where the map has none: `{ hi: { 'Prinsep Ghat': … } }`                   |
| `stations`           | Names of stations in a language, where the map has another one: `{ mr: { ANDH: … } }`                         |
| `opening`            | Pictures for the first two seconds: day, dusk and night                                                       |
| `hasAirport`         | There is an `airport.json`: runways, terminals and planes                                                     |

| In `scene.js`        | What it does                                                                                                   |
| -------------------- | -------------------------------------------------------------------------------------------------------------- |
| `landmarks`          | Buildings of your own, from the pieces in `src/engine/city/landmark-parts.js`. Houses in their `room` make way |
| `vehicles`           | Buses, autos, taxis: `mix` is how often each kind is seen, `types` are the models                              |
| `surfaces`, `parked` | Lawns and squares around the landmarks, and vehicles that stand there                                          |
| `bridges`            | Roads that are lifted: a line, a width and a height, and for ramps `ends` and `widths`. See `bridge-model.js`  |
| `airport`            | `{ buildings, planes, lamps }`: terminals of your own instead of plain halls. See `bangalore/airport/`         |

A sight with `isFar: true` is in the list but not on the tour.

## Two rules

- Nothing in this folder may import `src/core/city.js` or `src/core/city-scene.js`. They import this folder, and both would wait for each other.
- Take outlines from open maps and look at photos for the rest. No logos.

`CITY=pune npm test` checks trips, search, exits and texts of a city.

## Building a landmark

`cities/mumbai/landmarks/fort.js` is a good one to start from. A landmark is `{ x, z, angle, room, boxes, trees, people, make(b) }`, and `landmarkSet` puts them together.

What lies below the ground, such as a stepwell, goes into its `pit`: `{ y, holes, make(b) }`. The ground is open inside of the `holes`, which are outlines at the height `y`, and what `make` builds shows there and nowhere else. It needs a floor and walls all around, and nothing above may cover the holes. `cities/ahmedabad/landmarks/adalaj.js` has one.

| File in `src/engine/city` | Pieces                                                                                        |
| ------------------------- | --------------------------------------------------------------------------------------------- |
| `landmark-builder.js`     | `b` itself: walls, tiers, round shapes, vaults, and what a wall is made of (`STONE`, `JALI`…) |
| `monument-parts.js`       | Pointed arches, portals, arcades, columns, domes, battlements, steps, ponds                   |
| `gothic-parts.js`         | Storeys with arched windows, tiled roofs, gables, pinnacles, verandas, clocks                 |
| `statue-parts.js`         | Statues from smooth rings: standing, seated, dancing                                          |
| `landmark-parts.js`       | Stadiums, floodlights, towers                                                                 |
| `palace-parts.js`         | Balconies with domes, temple towers, roofs around a courtyard, walls that climb a hill        |
| `gardens.js`              | Rows of trees, scattered trees, visitors                                                      |
| `offices.js`              | Office blocks from their outlines, in seven looks (`offices.json`, see below)                 |
| `rail-yard.js`            | A big railway station: platforms, tracks, long trains, foot bridges                           |

`PLAIN` walls suit smooth things; without it a wall shows blocks of stone. Never put two surfaces at the same height: they flicker.

### Where the map is wrong or thin

Some keys of `build.json` help the scripts. All are optional, and `cities/mumbai/build.json` uses most of them:

| Key            | Meaning                                                                                                                                                                                                                                                                                                       |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `huts`         | Outlines of areas so dense that the map has only some of their houses. They are filled with small ones                                                                                                                                                                                                        |
| `offices`      | A district of offices to draw with real outlines: its area, heights and names. `build_offices.py` makes `offices.json`                                                                                                                                                                                        |
| `models`       | `[lat, lon, radius]`: no plain houses here                                                                                                                                                                                                                                                                    |
| `towers`       | Towers the map lacks: `[lat, lon, width, depth, angle, height]`                                                                                                                                                                                                                                               |
| `towersFrom`   | The height from which on a building is drawn as a tower of its own, in metres                                                                                                                                                                                                                                 |
| `towersWithin` | `[west, north, east, south]`: where the city's box is much wider than the city, so it reaches the skyline next door                                                                                                                                                                                           |
| `areas`        | A complex the map has but has no height for. The satellite height grid covers 90 m at a time, so it smears one number over every building in a site, and a site that is 46 identical blocks of 13 floors comes out as a single flat height. This gives them the storeys they are published to have. See below |
| `hills`        | `true` for a city that is not flat, `"slopes"` for one built on slopes. The heights are downloaded, main roads cut through                                                                                                                                                                                    |
| `terraces`     | Level ground on a hill, for a palace: `[x, z, width, depth, angle, height]`                                                                                                                                                                                                                                   |
| `notTowers`    | Names of buildings with a wrong height                                                                                                                                                                                                                                                                        |
| `wrongHeights` | Names of houses whose height is wrong in the map, so that it is estimated like that of the others                                                                                                                                                                                                             |
| `rename`       | Better names of stations: `{ "Anandnagar": "Anand Nagar" }`                                                                                                                                                                                                                                                   |
| `local`        | Their names in the language of the city, where the map has none, and `hindi` for those in Hindi                                                                                                                                                                                                               |

#### `areas`, in full

Only where a floor count is **published** — a builder's or a housing society's own figure. Never a guess:
a wrong number is worse than the honest approximation the app already makes.

```json
"areas": [
  {
    "at": [19.00491, 73.01555, 400],
    "floors": 13,
    "from": 600,
    "to": 1000,
    "except": ["Seawoods Estates Club House", "Shops 9 to 14"]
  }
]
```

| Field    | Meaning                                                                                                                                                                                                        |
| -------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `at`     | `[lat, lon, radius in metres]`                                                                                                                                                                                 |
| `floors` | The published storeys. The height becomes `floors * 3.2 + 1`                                                                                                                                                   |
| `from`   | Only buildings of this footprint in m² and larger are lifted. Optional                                                                                                                                         |
| `to`     | And no larger than this. **A building much bigger than a block is a school or a club house, never a tower**, and those are often unnamed in the map, so size is the only thing that tells them apart. Optional |
| `except` | Exact names left at their own height. Needed for what is neither tower-sized nor oversized, and for anything easier to name than to measure. Optional                                                          |

A radius alone is not enough. In the NRI Complex at Seawoods it lifted 450 buildings to 43 m, among
them the club house of both phases, the shops, the guest house, the courts and the pump houses.

`from` alone is not enough either: that club house is 1,590 m² where a real block is 855 m², so it is
the **larger** of the two, and only its name keeps it down. An entry that used neither lifted the
Delhi Public School, at 4,646 m². Check the build log line: it names how many houses were lifted.

Note the plain form `[lat, lon, radius, floors]` also works.

**Delete `shapes.pkl` and `names.*.npy` from the work folder after changing this**, or the cached
shapes skip the step that records the names `except` matches on.

## Vehicles

`makeCar` knows `hatchback`, `sedan`, `suv`, `van` and `classic`; `makeCityBus` takes bands, words and boards. Vehicles further than 95 metres away are drawn from a simpler `farParts`. For a parking place use `besideRoad` from `src/engine/city/outlines.js`: it gives the ground and the vehicles.
