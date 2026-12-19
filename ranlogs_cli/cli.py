"""Command line entry point."""

import argparse
import locale
from pathlib import Path
import sys

from . import __version__
from .reader import DEFAULT_URL, LoadError, load_posts


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read Ranlogs in your terminal.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--url", default=DEFAULT_URL, help="published Ranlogs page URL")
    source.add_argument("--file", type=Path, help="read a locally generated HTML page")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true", help="print dates and titles")
    mode.add_argument("--read", metavar="DATE", help="print a post for this date")
    parser.add_argument("--version", action="version", version=f"ranlogs {__version__}")
    args = parser.parse_args(argv)

    def load():
        return load_posts(args.url, args.file)

    try:
        posts, source_name = load()
    except LoadError as exc:
        print(f"ranlogs: {exc}", file=sys.stderr)
        return 1

    if args.read is not None:
        post = next((post for post in posts if post.date == args.read), None)
        if post is None:
            print(f"ranlogs: no log dated {args.read}", file=sys.stderr)
            return 1
        print(f"{post.date}\n\n{post.body}")
        if source_name == "Cached, offline":
            print(source_name, file=sys.stderr)
        return 0

    if args.list or not (sys.stdin.isatty() and sys.stdout.isatty()):
        for post in posts:
            print(f"{post.date}  {post.title}")
        if source_name == "Cached, offline":
            print(source_name, file=sys.stderr)
        return 0

    try:
        import curses
        from .tui import run
    except ImportError:
        print("ranlogs: terminal mode requires curses (windows-curses on Windows).", file=sys.stderr)
        return 1
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass
    try:
        curses.wrapper(run, posts, source_name, load)
    except KeyboardInterrupt:
        pass
    except curses.error as exc:
        print(f"ranlogs: could not start terminal mode: {exc}. Try --list.", file=sys.stderr)
        return 1
    return 0
