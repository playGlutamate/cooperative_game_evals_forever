#!/bin/sh
# Makes a folder of plain files that plays the battle in a browser, with no server: ./build.sh <new folder>
# Needs git, cmake and Emscripten (`apt install emscripten`, or `brew install emscripten`).
set -eu

here=$(cd "$(dirname "$0")" && pwd)
environment=$here/../environment
host=$environment/emulator
folder=${1:?name a new folder}
commit=$(sed -n 's/^commit=\([0-9a-f]*\).*/\1/p' "$host/build.sh")
source=$(sed -n 's/^source=//p' "$host/build.sh")

if [ -e "$folder" ]; then
	echo "build.sh: $folder exists already, name a new folder" >&2
	exit 1
fi
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

git init -q "$work/mgba"
git -C "$work/mgba" fetch -q --depth 1 "$source" "$commit"
git -C "$work/mgba" checkout -q --detach FETCH_HEAD
if [ "$(git -C "$work/mgba" rev-parse HEAD)" != "$commit" ]; then
	echo "build.sh: the download is not mGBA commit $commit" >&2
	exit 1
fi

emcmake cmake -S "$here" -B "$work/build" -DCMAKE_BUILD_TYPE=Release \
	-DMGBA_SOURCE="$work/mgba" -DMGBA_COMMIT="$commit" >"$work/log" 2>&1 &&
	cmake --build "$work/build" --target gba_host --parallel >>"$work/log" 2>&1 || {
	tail -n 40 "$work/log" >&2
	exit 1
}

page=$work/page
mkdir "$page"
cp "$work"/build/gba_host.* "$page/"
cp "$environment"/web/* "$here"/*.js "$here"/*.css "$environment/rom/dendrology_battle.gba" "$page/"
python3 - "$page/index.html" <<'PYTHON'
import sys
from pathlib import Path

page = Path(sys.argv[1])
text = page.read_text(encoding="utf-8")
license = """<p class="license">Game: <a href="https://creativecommons.org/licenses/by-nc/4.0/" target="_blank">CC BY-NC 4.0</a>.
      Emulator: mGBA, MPL 2.0. <a href="LICENSES.txt" target="_blank">All licenses</a></p>"""
for before, new in (
    # console.js goes first: it answers what game.js asks of its server.
    ('<script type="module" src="game.js">', '<script type="module" src="console.js"></script>'),
    ('<script type="module" src="console.js">', '<link rel="stylesheet" href="browser.css">'),
    ("</main>", license),
):
    assert text.count(before) == 1, before
    text = text.replace(before, f"{new}\n    {before}")
page.write_text(text, encoding="utf-8")
PYTHON

emscripten=$(em-config EMSCRIPTEN_ROOT)
version=$(tr -d '"' <"$emscripten/emscripten-version.txt")
{
	sed "s/@EMSCRIPTEN@/$version/g; s/@MGBA@/$commit/g" "$here/LICENSES.txt"
	for name in LICENSE src/third-party/blip_buf/license.txt src/third-party/inih/LICENSE.txt; do
		printf '\n\n===== mGBA, %s =====\n\n' "$name"
		cat "$work/mgba/$name"
	done
	printf '\n\n===== musl, the C library in Emscripten =====\n\n'
	cat "$emscripten/system/lib/libc/musl/COPYRIGHT"
} >"$page/LICENSES.txt"
mv "$page" "$folder"
echo "built $folder"
