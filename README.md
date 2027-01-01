# urbn3d

Real cities in 3D, in the browser: every house, street and tree from open map data, traffic, day and night, and a metro that runs.

**Live: [urbn3d.pages.dev](https://urbn3d.pages.dev)**

![Bangalore](docs/city.webp)

- **Nine cities so far:** Bangalore, Mumbai, Navi Mumbai, Hyderabad, Delhi, Ahmedabad, Jaipur, Kolkata and Pune, each with its own colours, landmarks, buses and autos.
- **Look around:** from above, flying, walking, driving an auto, behind a bus, or on a tour of the landmarks.
- **The metro:** trains, stations, tunnels, and trips from door to door with the right exit. It can be switched off.
- **Light:** a city opens with about 3 to 4 MB and streams the rest. It lowers its detail by itself on slow devices, and works on phones.
- **Any other city in the world:** ask Claude Code or Codex for it, or run one command.

## Quick start

You need [Node.js](https://nodejs.org) 22 or newer.

```bash
git clone --depth 1 https://github.com/prabhat-gp/urbn3d.git
cd urbn3d
npm install
npm run dev
```

Open http://127.0.0.1:5190.

## Pages

| Address        | What it shows                                                        |
| -------------- | -------------------------------------------------------------------- |
| `/`            | India in 3D, in the light of this moment: a click on a city opens it |
| `/ahmedabad`   | Ahmedabad                                                            |
| `/bangalore`   | Bengaluru (`/bengaluru` leads here too)                              |
| `/delhi`       | Delhi                                                                |
| `/hyderabad`   | Hyderabad                                                            |
| `/jaipur`      | Jaipur                                                               |
| `/kolkata`     | Kolkata                                                              |
| `/mumbai`      | Mumbai                                                               |
| `/navi-mumbai` | Navi Mumbai                                                          |
| `/pune`        | Pune                                                                 |

Every folder in `cities/` gets its page, its place in the list and, in India, its name on the map by itself. A famous building on the map is a line in [src/home/famous.js](src/home/famous.js) and one in `tools/build_miniatures.js`. `/?hour=19` shows India at another hour. Older links such as `/?city=mumbai` still work.

## Your city, made by your AI

Add the skill to Claude Code, Codex, or another agent that reads skills:

```bash
npx skills add prabhat-gp/urbn3d
```

Then ask for a city:

> Make Copenhagen in 3D

It gets this code, builds the city from open map data and gives you a link. Then it matches the colours, taxis and buses, models the famous places after photos, and checks what it made. Go on from there: "make the opera house better", "add a taxi game", "put it online".

You need git, Node.js 20.19 or newer, Python 3.11 or newer, and up to 1 GB for the downloads. The map data needs no account and no key. The work of the AI runs on your own plan. What it follows is in [skills/3d-city](skills/3d-city/SKILL.md).

## Your city, by hand

The same without an AI. You also need Python 3.11 or newer. This looks the city up, downloads the open data, and builds it:

```bash
npm run city -- Pune
```

Then open http://127.0.0.1:5190/pune. Pune took 5 minutes on an old laptop with a fast line, and 0.4 GB in `work/`, which you can delete afterwards. More choices:

| Choice                 | What it does                                                                                       |
| ---------------------- | -------------------------------------------------------------------------------------------------- |
| `--km 8`               | How far the city goes to each side. Without it, as far as the metro does, or 6 where there is none |
| `--at 18.5204,73.8567` | The middle, if the name is not found                                                               |
| `--like mumbai`        | Whose colours it starts with. Without it, dry ones in South Asia and green ones elsewhere          |

What comes out has real houses, streets, trees, water, towers, metro lines, stations and exits. Landmarks, colours, buses and signs are what makes
it that city: [cities/README.md](cities/README.md) says how to add them.

The clock, the sun and the side of the road follow the country. A city without a metro opens without the trip planner. Outside South Asia there are
taxis in place of auto rickshaws, and no prices until you put them in.

Where the map is thin, so is the city: the best ones are those that OpenStreetMap knows well.

## Commands

| Command           | What it does                                                                                                            |
| ----------------- | ----------------------------------------------------------------------------------------------------------------------- |
| `npm run dev`     | Starts the site and updates it while you edit                                                                           |
| `npm run city`    | Builds the data of a city                                                                                               |
| `npm run build`   | Builds the site into `dist/`: plain files for any web server. `VITE_CITY=mumbai` makes a site that opens with that city |
| `npm run preview` | Shows the built site                                                                                                    |
| `npm test`        | Tests trips, exits, search and texts. `CITY=mumbai` in front for another city. Delhi is large: `ROUNDS=0.02` too        |
| `npm run check`   | Formatting, lint, tests and build: run it before you commit                                                             |

## Put it online

The site is plain files, so any host will do. urbn3d.pages.dev is on Cloudflare Pages, connected to this repository:

| Setting           | Value                                         |
| ----------------- | --------------------------------------------- |
| Production branch | `main`: every merge goes live by itself       |
| Build command     | `SITE=https://urbn3d.pages.dev npm run build` |
| Output folder     | `dist`                                        |
| Node.js           | 22 (`NODE_VERSION`)                           |

`SITE` is the address of your own site. It is used for search engines and for the picture of a shared link, and may be left out.

## Structure

```
index.html       the first page, with India in 3D
city.html        the page of a city
src/
  home/          the first page, and how every city gets its own
  start.js       the opening film at once, then the rest
  main.js        starts the planner and a flat map first, then the 3D city
  app.js         clicks, keys and links
  world.js       puts the 3D view together: engine, metro and one city
  core/          which city, and its data
  engine/        what every city shares: picture, light, camera, houses, streets, traffic, vehicles
  metro/         the metro as a layer on top: trains, stations, tunnels, trip planning
  plain/         what a new city starts with
  ui/            the panel, one file for each part of it
  i18n/          the texts in Hindi, Kannada and Marathi; English is the key
  styles/
cities/NAME/     what only this city has: colours, landmarks, vehicles, the tour
public/data/NAME/  the data the scripts make
tools/           the scripts for the data, and in site/ what the build adds: a page for each city, small fonts, the offline worker
skills/          what an AI agent follows to make a city
tests/
```

## Good to know

- Bangalore follows the published timetable. For the other cities there is none in open data, so their times and fares are made from press reports and are approximate. The app says so. In a city that was just built, the times of the trains are only examples.
- Microsoft Clarity counts visits on urbn3d.pages.dev only, and all words on the page are masked. Your own copy counts nothing, unless you build it with `VITE_CLARITY` set to your Clarity project. The location of a person stays on the device.
- To stay light, a page asks for everything it needs at once, and phones get smaller pictures and fewer pixels. What you have opened also opens without network.
- Heights of most houses are estimated from space, so a single house can be wrong.

## Contributing

Bugs, landmarks and whole cities are welcome: [CONTRIBUTING.md](CONTRIBUTING.md) says how. Branch from `qa` and open the pull request to `qa`. Show the city you built in [Discussions](https://github.com/prabhat-gp/urbn3d/discussions).

## Licence

Code: [MIT](LICENSE). Data: ODbL and CC BY 4.0, see [DATA-LICENCES.md](DATA-LICENCES.md). Not connected with any metro or bus company.
