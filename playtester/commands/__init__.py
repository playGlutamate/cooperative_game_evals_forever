"""One file for each command. A new file here is a new command, and no other file changes.

A command has:

    '''What `playtester <name> --help` says first.'''
    SUMMARY = "one line for the list of commands"
    ORDER = 30                                                      # optional: its place in that list
    def add_arguments(parser: argparse.ArgumentParser) -> None: ...
    def run(args: argparse.Namespace) -> int: ...                   # 0 good, 1 not good

Raise `PlaytesterError(message, fix)` for whatever the person can mend. Import heavy or optional packages
inside `run`: this file is also loaded to print the list of commands.
"""
