#!/bin/sh
# Fetches the games that live in repositories of their own: fetch_linked_games.sh [the commit before the change]
# If somebody deletes such a repository, that must not stop everybody's checks, so it is only a warning. It is a
# failure for a change that adds or moves that link.
set -eu

since=${1:-}
[ -f .gitmodules ] || exit 0
export GIT_TERMINAL_PROMPT=0 # a private repository fails, and does not wait for a password

git config --file .gitmodules --get-regexp '\.path$' | while read -r _ path; do
	if git submodule update --init --depth 1 -- "$path"; then
		continue
	fi
	if [ -n "$since" ] && ! git diff --quiet "$since" -- "$path" .gitmodules; then
		echo "::error::The linked game $path cannot be fetched. Is its repository public, and is the commit there?"
		exit 1
	fi
	echo "::warning::The linked game $path cannot be fetched, so nothing in it is checked."
done
