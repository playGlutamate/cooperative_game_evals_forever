#!/bin/sh
# Installs Emscripten on the Ubuntu of GitHub's machines. The usual mirror is fast, but it once sent the packages at
# a crawl for ten minutes. So it gets a time limit, and then Ubuntu's own server sends what is still missing.
set -eu

limit=${1:-120} # seconds; the download usually takes less than 40
mirrors=${MIRRORS:-/etc/apt/apt-mirrors.txt}

fetch() {
	sudo timeout "$limit" apt-get update
	sudo timeout "$limit" apt-get install --yes --no-install-recommends --download-only emscripten
}

if ! fetch; then
	echo "::warning::The mirror is too slow or does not answer. Trying Ubuntu's own server."
	if [ -f "$mirrors" ]; then
		echo "http://archive.ubuntu.com/ubuntu/" | sudo tee "$mirrors"
	fi
	limit=$((limit * 5))
	fetch
fi
sudo apt-get install --yes --no-install-recommends emscripten
