#!/bin/sh
# Builds the emulator on your own computer: says what is missing first, then runs build.sh.
# The tasks copy build.sh into their images, so changing that one would change released tasks.
set -eu

missing=
need() { # <what to install> <how> <any one of these commands>...
	what=$1 how=$2
	shift 2
	for name; do
		if command -v "$name" >/dev/null 2>&1; then return; fi
	done
	echo "setup.sh needs $what. $how" >&2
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
	echo "setup.sh needs Apple's developer tools. Run: xcode-select --install" >&2
	missing=yes
fi
if [ -n "$missing" ]; then exit 1; fi

exec "$(dirname "$0")/build.sh" "$@"
