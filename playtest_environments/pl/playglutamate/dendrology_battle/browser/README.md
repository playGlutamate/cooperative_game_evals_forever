# The battle in a browser, without a server

An experiment, and not part of the site yet. It builds the same emulator, `../environment/emulator/gba_host.c` with the
same mGBA commit, for the browser:

```bash
./build.sh /tmp/battle          # needs git, cmake and Emscripten; about 30 seconds
python3 -m http.server -d /tmp/battle
```

The folder is about 1.2 MB, or 0.7 MB as a server sends it. The page is `../environment/web/`, unchanged: `console.js`
answers what it would ask of `server.py`, and `view.js` says what `view.py` says. One player only.

`LICENSES.txt` goes into the folder with the full license texts. Whoever hands the folder on must keep it there.
