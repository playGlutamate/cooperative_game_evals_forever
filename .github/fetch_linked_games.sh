#!/bin/sh
# Fetches the games that live in repositories of their own: fetch_linked_games.sh [the commit before the change]
# If somebody deletes such a repository, that must not stop everybody's checks, so it is only a warning. It is a
# failure for a change that adds or moves that link.
set -eu

since=${1:-}
export GIT_TERMINAL_PROMPT=0 # a private repository fails, and does not wait for a password

# The address of the game at $path, as the .gitmodules that $@ names has it. Nothing if it has none.
address() {
	name=$(git config "$@" --get-regexp '\.path$' 2>/dev/null |
		awk -v path="$path" 'substr($0, index($0, " ") + 1) == path { sub(/\.path$/, "", $1); print $1; exit }')
	if [ -n "$name" ]; then git config "$@" --get "$name.url" || true; fi
}

# Git's own list of links, because .gitmodules can lack one: `git add` on a folder with its own .git makes such a link.
git -c core.quotePath=false ls-files -s | sed -n 's/^160000 [0-9a-f]* [0-9]	//p' | while read -r path; do
	url=$(address --file .gitmodules)
	# Git also says that all is well when .gitmodules tells it to fetch nothing, so look whether the game is there.
	if [ -n "$url" ] && git submodule update --init --checkout --depth 1 -- "$path" </dev/null && [ -e "$path/.git" ]; then
		continue
	fi
	if [ -n "$since" ] && { ! git diff --cached --ignore-submodules=none --quiet "$since" -- "$path" || [ "$url" != "$(address --blob "$since:.gitmodules")" ]; }; then
		if [ -z "$url" ]; then
			echo "::error::$path is a git repository of its own. Remove its .git folder and add it again, or link it with git submodule add."
		else
			echo "::error::The linked game $path cannot be fetched. Is its repository public, and is the commit there?"
		fi
		exit 1
	fi
	echo "::warning::The linked game $path cannot be fetched, so nothing in it is checked."
done
