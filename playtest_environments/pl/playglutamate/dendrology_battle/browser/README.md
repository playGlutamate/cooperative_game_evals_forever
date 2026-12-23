# The battle in a browser, without a server

The same emulator as in `../environment/emulator/`, built for the browser, with the same page:

```bash
./build.sh /tmp/battle          # needs git, cmake, Python and Emscripten, and takes about 30 seconds
python3 -m http.server -d /tmp/battle
```

To get Emscripten: `sudo apt install emscripten` or `brew install emscripten`. It has been built with version 3.1.6 on
Ubuntu 24.04. The new folder holds plain files with relative links, so it works in any folder of a web server. A first visit
loads about 0.7 MB. There is one player only: versus needs the server.

| File | |
|---|---|
| `machine.js` | the console and its cartridge, as `emulator.py` and `cartridge.py` |
| `view.js` | what the screen shows, as `game_view` in `view.py` |
| `console.js` | answers what the page asks of `server.py`, at the speed of `live.py` |
| `LICENSES.txt` | goes into the folder with the full texts. Whoever hands the folder on must keep it there |

`tests/` compares `view.js` with `view.py`. With a built folder it also compares every picture and sound of two battles
with `same_everywhere.json`:

```bash
DENDROLOGY_BROWSER=/tmp/battle uv run pytest playtest_environments/pl/playglutamate/dendrology_battle/browser
```
