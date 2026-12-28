# Right exit

A NYC subway guide for when you are already underground. Pick your station and train, then where you are headed. It says which end of the train to walk to and which street corner to come out at, or how to reach another train. After the first open it works without a signal.

Unofficial. Not made or endorsed by the MTA.

## Layout

```
site/        the app: plain HTML and JavaScript, no build step
  data/      station, place and street-corner data (generated)
  sw.js      saves the app for offline use (generated)
tools/       scripts that generate site/data and sw.js
test/        offline test
```

## Run it

```
python3 -m http.server -d site 8000
```

Open http://localhost:8000. Offline saving needs `localhost` or an HTTPS address.

To test offline use (needs Playwright): `node test/offline.js`

## Change it

- After any edit in `site/`, run `python3 tools/3_sw.py`. Without it, phones keep the old version.
- To refresh the data, run `tools/refresh.sh`. The MTA changes train schedules a few times a year.
- Phones pick up a new version when the app is opened with a signal, and show it on a later launch.

## How "front" and "back" are worked out

Track shapes in the MTA schedule give the way each line faces at each platform. Exit coordinates are measured along the mapped platform in that direction: the last third is the front, the first third is the back. This is done per line, because at some stations trains with the same direction label face opposite ways (M and J at Essex St).

## Known gaps

- No data on passageways between platform and street. Directions after the platform are "follow signs for this corner".
- Some entrances serve one direction only, and the MTA list does not say which.
- No live closures or elevator outages.
- Corner names are calculated from coordinates and may differ from station signs.
- Two platforms are not mapped, so front and back there are estimates: the S at Times Sq and the E at Jamaica-Van Wyck.
- Directions have not been checked in person.

## Data

- MTA subway schedule feed (GTFS), and MTA Subway Entrances and Exits (data.ny.gov)
- Platforms, streets and places from Overture Maps. Platforms and streets are © OpenStreetMap contributors, under the ODbL.
- Inter typeface, SIL Open Font License
