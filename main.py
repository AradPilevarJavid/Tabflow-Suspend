"""Run TabFlow-Suspend interactively, via redirected input, or from a file."""

import argparse
import sys
from typing import TextIO

from tabflow.session import Session


def run(source: TextIO, destination: TextIO, backend: str) -> None:
    session = Session(backend)
    for line in source:
        for result in session.execute(line):
            print(result, file=destination)
        destination.flush()
        if session.ended:
            break


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--heap", choices=("binary", "fibonacci"), default="binary")
    parser.add_argument("file", nargs="?", help="command file; defaults to standard input")
    args = parser.parse_args()
    try:
        if args.file is None:
            run(sys.stdin, sys.stdout, args.heap)
        else:
            with open(args.file, encoding="utf-8-sig") as source:
                run(source, sys.stdout, args.heap)
    except KeyboardInterrupt:
        # Ctrl+C is a normal way to quit; leave the prompt on a fresh line
        # without a traceback and report the conventional SIGINT status.
        print(file=sys.stderr)
        return 130
    except (OSError, UnicodeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
