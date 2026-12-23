# The page of Carrot Count Sheep

This is what `uv run python -m core.cli play` opens. The rules are in [`environment/`](../environment), and this folder holds only what
is for people:

- **After a win**, the page ranks your moves beside the shortest solution and every model with a posted win of
  [`basic_play_test`](../derived_tasks/basic_play_test). Post an attempt there and its model joins the list.
- **Watch** plays an attempt on the board and shows the playtest note that the agent wrote.
- On a phone, swipe on the board or tap a tile beside the carrot.
- A level file can name its title and author, and the page shows them.

## Change the page here, not in `environment/`

Released tasks copy `environment/` into their containers. If a file there changes, agents meet something else than the models
whose results are posted, and `core.cli validate` says so. Nothing here is copied, so change it as often as you like.
`environment/web/` keeps the plain page that the results were made with. `render.js`, which draws the board, and the pictures
are used from there.

`carrot_page.py` adds two requests to the game's own [HTTP API](../environment/README.md#http-api):

| Request | Response |
|---|---|
| `GET /api/level` | The title and author from the level file, empty for level 1 |
| `GET /api/attempts` | The shortest win, and each model's best posted win with its states and note |
