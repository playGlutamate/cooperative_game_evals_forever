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

mkdir "$folder"
folder=$(cd "$folder" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

git init -q "$work/mgba"
git -C "$work/mgba" fetch -q --depth 1 "$source" "$commit"
git -C "$work/mgba" checkout -q --detach FETCH_HEAD
if [ "$(git -C "$work/mgba" rev-parse HEAD)" != "$commit" ]; then
	echo "build.sh: the download is not mGBA commit $commit" >&2
	exit 1
fi

# CMake's checks find functions that Emscripten only pretends to have, so those are answered here. No threads:
# a page may only use them when its server sends special headers, and GitHub Pages cannot.
flags="-D_GNU_SOURCE -DDISABLE_THREADING"
missing="-DHAVE_PTHREAD=OFF -DHAVE_PTHREAD_CREATE=OFF -DHAVE_STRLCPY=OFF -DHAVE_POPCOUNT32=OFF"
missing="$missing -DHAVE_SNPRINTF_L=OFF -DHAVE_CRC32=OFF"
functions=$(sed -n 's/^GBA_API .*[ *]\(gba_[a-z_]*\)(.*/_\1/p' "$host/gba_host.h" | paste -sd, -)
{
	# shellcheck disable=SC2086
	emcmake cmake -S "$host" -B "$work/build" -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
		-DMGBA_SOURCE="$work/mgba" -DMGBA_COMMIT="$commit" -DCMAKE_C_FLAGS="$flags" $missing &&
		cmake --build "$work/build" --target mgba --parallel &&
		# The host must see the same definitions as the library: they change the layout of its structs.
		definitions=$(python3 -c '
import json, shlex, sys
for entry in json.load(open(sys.argv[1])):
    if entry["file"].endswith("gba_host.c"):
        words = shlex.split(entry["command"])
        print("\n".join(word for word in words if word.startswith("-D")))
' "$work/build/compile_commands.json") &&
		printf '%s\n' "$definitions" | sed 's/["\\]/\\&/g' >"$work/definitions" &&
		emcc -O3 "@$work/definitions" -I"$work/mgba/include" "$host/gba_host.c" "$work/build/mgba/libmgba.a" \
			-o "$folder/gba_host.mjs" -sMODULARIZE=1 -sEXPORT_ES6=1 -sENVIRONMENT=web,worker -sFILESYSTEM=0 \
			-sALLOW_MEMORY_GROWTH=1 -sEXPORTED_FUNCTIONS="$functions,_malloc,_free" \
			-sEXPORTED_RUNTIME_METHODS=HEAPU8
} >"$work/log" 2>&1 || {
	tail -n 40 "$work/log" >&2
	exit 1
}

cp "$environment"/web/* "$here"/*.js "$here"/*.css "$environment/rom/dendrology_battle.gba" "$folder/"
python3 - "$folder/index.html" <<'PYTHON'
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
} >"$folder/LICENSES.txt"
echo "built $folder"
