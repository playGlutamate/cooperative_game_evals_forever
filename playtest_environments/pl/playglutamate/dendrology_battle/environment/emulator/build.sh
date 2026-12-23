#!/bin/sh
# Builds libgba_host from a pinned mGBA: ./build.sh [output folder]. Needs git, cmake and a C and C++ compiler.
set -eu

here=$(cd "$(dirname "$0")" && pwd)
output=${1:-$here/build}
commit=26b7884bc25a5933960f3cdcd98bac1ae14d42e2 # mGBA 0.10.5
source=https://github.com/mgba-emu/mgba.git

missing=
need() { # <what to install> <how> <any one of these commands>...
	what=$1 how=$2
	shift 2
	for name; do
		if command -v "$name" >/dev/null 2>&1; then return; fi
	done
	echo "build.sh needs $what. $how" >&2
	missing=yes
}
system="On macOS: xcode-select --install. On Debian or Ubuntu: sudo apt install"
need git "$system git" git
need CMake "Run: uv tool install cmake" cmake
need make "$system build-essential" make gmake ninja
c=${CC:-cc} cxx=${CXX:-c++}
need "a C compiler" "$system build-essential" "${c%% *}" gcc clang
need "a C++ compiler" "$system build-essential" "${cxx%% *}" g++ clang++
# A new Mac has these commands, but until its developer tools are installed they only offer to install them.
if [ "$(uname)" = Darwin ] && [ "$(command -v cc)" = /usr/bin/cc ] && ! xcode-select -p >/dev/null 2>&1; then
	echo "build.sh needs Apple's developer tools. Run: xcode-select --install" >&2
	missing=yes
fi
if [ -n "$missing" ]; then exit 1; fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

git init -q "$work/mgba"
git -C "$work/mgba" fetch -q --depth 1 "$source" "$commit"
git -C "$work/mgba" checkout -q --detach FETCH_HEAD
if [ "$(git -C "$work/mgba" rev-parse HEAD)" != "$commit" ]; then
	echo "build.sh: the download is not mGBA commit $commit" >&2
	exit 1
fi

cmake -S "$here" -B "$work/build" -DCMAKE_BUILD_TYPE=Release \
	-DMGBA_SOURCE="$work/mgba" -DMGBA_COMMIT="$commit" >"$work/log" 2>&1 &&
	cmake --build "$work/build" --target gba_host --parallel >>"$work/log" 2>&1 || {
	tail -n 40 "$work/log" >&2
	exit 1
}

mkdir -p "$output"
for library in "$work"/build/libgba_host.*; do
	# Moved into place, so a program that has the old one open keeps it.
	cp "$library" "$output/.new" && mv -f "$output/.new" "$output/$(basename "$library")"
	echo "built $output/$(basename "$library")"
done
