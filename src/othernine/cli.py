"""othernine demo | review | matches | check | fit"""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from . import __version__
from .io import FIT_MATCHES, TEST_MATCHES, DataError, load_match, open_matches


def _target(out: str | None, name: str, several: bool = False) -> Path:
    """Where to write: the file asked for, or `name` in the folder asked for."""
    path = Path(out or name)
    return path / name if several and out or path.is_dir() else path


def _open(path: Path, show: bool) -> None:
    print(f"wrote {path} ({path.stat().st_size / 1e6:.1f} MB): open it in any browser")
    if show:
        webbrowser.open(path.resolve().as_uri())


def _demo(args: argparse.Namespace) -> None:
    from .demo import demo_match
    from .review import write_review
    _open(write_review(demo_match(), _target(args.out, "demo.html")), args.open)


def _review(args: argparse.Namespace) -> None:
    from .review import write_review
    for match_id in args.match:
        out = _target(args.out, f"review-{match_id}.html", several=len(args.match) > 1)
        _open(write_review(match_id, out), args.open)


def _matches(args: argparse.Namespace) -> None:
    for m in open_matches():
        kind = "learned on" if m["id"] in FIT_MATCHES else "tested on"
        print(f"{m['id']}  {m['date']}  {m['home']} v {m['away']}  (the map was {kind} it)")


def _check(args: argparse.Namespace) -> None:
    from .checks import as_text, run_checks
    print(f"Recomputing the test on {len(TEST_MATCHES)} matches the map never saw "
          "(the first time, this downloads about 900 MB) ...", file=sys.stderr)
    result = run_checks(TEST_MATCHES, args.jobs)
    print(as_text(result))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")


def _fit(args: argparse.Namespace) -> None:
    from .possessions import match_possessions, stack
    from .valuemap import ValueMap
    ids = args.match or list(FIT_MATCHES)
    data = stack([match_possessions(load_match(m)) for m in ids]).rows
    known = int(np.isfinite(data.log_danger).sum())     # a few have no chance value to learn from
    info = {"matches": ids, "possessions": known,
            "outcome": "log of the highest EPV the opponent reaches in the next 8 s",
            "unit": "log danger per defender"}
    ValueMap.fit(data, info=info).save(args.out or "valuemap.json")
    print(f"learned from {known} possessions in {len(ids)} matches: "
          f"{args.out or 'valuemap.json'}")


def main(argv: list[str] | None = None) -> None:
    """The command line. Problems with files or the internet end in one line, not in a traceback."""
    parser = argparse.ArgumentParser(prog="othernine", description="After you lose the ball: whose "
                                     "run home matters most, and did he make it?")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name: str, run: Callable[[argparse.Namespace], None], text: str,
            *options: tuple[tuple[str, ...], dict[str, Any]]) -> None:
        p = sub.add_parser(name, help=text, description=text)
        for flags, kw in options:
            p.add_argument(*flags, **kw)
        p.set_defaults(run=run)

    out = (("-o", "--out"), dict(help="file or folder to write to"))
    show = (("--open",), dict(action="store_true", help="open it in the browser"))
    add("demo", _demo, "the match review for an invented match; downloads nothing", out, show)
    add("review", _review, "the match review for SkillCorner Open Data matches",
        (("match",), dict(nargs="+", type=int, help="match id, e.g. 1996436")), out, show)
    add("matches", _matches, "list the open matches")
    add("check", _check, "recompute every number of the test",
        (("-j", "--jobs"), dict(type=int, default=4, help="matches at a time (default: 4)")), out)
    add("fit", _fit, "learn a value map from matches of your choice",
        (("match",), dict(nargs="*", type=int, help="match ids (default: the ten it ships with)")),
        out)
    args = parser.parse_args(argv)
    try:
        args.run(args)
    except DataError as error:
        sys.exit(f"othernine: {error}")
    except OSError as error:
        sys.exit(f"othernine: cannot use {error.filename or 'that file'}: {error.strerror or error}")
    except KeyboardInterrupt:
        sys.exit("\nothernine: stopped")


if __name__ == "__main__":
    main()
