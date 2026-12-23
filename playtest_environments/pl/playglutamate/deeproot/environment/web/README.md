# The Deeproot film player

Plays a recorded run (`deeproot-film/1`) in 3D in the browser. It draws only what the film says and knows no game rules.

```bash
cd playtest_environments/pl/playglutamate/deeproot/environment/web
# A real run: the reference bot wins on seed 23.
python3 film_page.py ../films/first_win.json /tmp/run.html --note "Reference bot, before any training"

# SYNTHETIC: scripted, no bot played it.
python3 synthetic_film.py /tmp/demo.json
python3 film_page.py /tmp/demo.json /tmp/demo.html
```

Each page holds the player and its film. Open it from disk; it needs no server and loads nothing from the network.
Opening `index.html` itself asks for a film file. The browser needs WebGL 2.

## Watching

| Action | Keyboard | Mouse or touch |
|---|---|---|
| Play, pause | Space or K | Play |
| Three seconds back, forward | Left, Right | The bar; diamonds are milestones |
| Look around | | Drag; scroll or pinch to zoom |
| Give the camera back | D | Director |
| Short version, or every step | L | Short cut, Every step |
| Speed | S | 1× |

The short version runs about a minute and a half, whatever the length of the run: it slows down for milestones and
fights and races through the rest. When the keeper digs where no camera fits, the island is cut open.

If the system asks for reduced motion, cameras stand still, particles and wind are off, and nothing moves until Play.

Options in the address: `?play` starts at once, `?at=42` opens at a second, `?every` shows every step, `?sharp` keeps
full resolution on a slow machine, `?bare` hides the controls.

## What is decoration

The rocky underside, the faint light around the keeper underground, clouds, blades of grass, the flowers that open after the bloom, the scarf and all particles are
added by the player. They are not in the film and mean nothing in the game.

## Files

- `synthetic_film.py`: writes the scripted film. Its `"synthetic": true` puts a badge on the page, which stays visible.
  Some seeds leave the script no path and stop with an error; 3, 5 and 7 work.
- `film_page.py`: packs a film and the player into one file.
- `src/film.js` reads films, `world.js` holds blocks, light and meshes, `shaders.js` and `renderer.js` draw,
  `actors.js` poses bodies, `particles.js`, `director.js` plans cuts and cameras, `player.js` runs the page.
- `src/art.js`: every texture, drawn by code. A block name it does not know gets a look derived from the name.

No libraries and no image files. Code and the art it draws are Apache-2.0.

`docs/media/deeproot_*` shows that real run: seed 23, the reference bot with numbers set by hand, before any training.
