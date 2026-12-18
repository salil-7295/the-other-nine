"""othernine demo | review | matches | check | fit"""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path

from . import __version__
from .io import FIT_MATCHES, TEST_MATCHES, load_match


def _open(path: Path, show: bool) -> None:
    print(f"wrote {path} ({path.stat().st_size / 1e6:.1f} MB): open it in any browser")
    if show:
        webbrowser.open(path.resolve().as_uri())


def _demo(args) -> None:
    from .demo import demo_match
    from .review import write_review
    _open(write_review(demo_match(), args.out or "demo.html"), args.open)


def _review(args) -> None:
    from .review import write_review
    for match_id in args.match:
        out = args.out if len(args.match) == 1 else None
        _open(write_review(int(match_id), out), args.open)


def _matches(args) -> None:
    from .io import match_list
    for m in match_list():
        kind = "learned on" if m["id"] in FIT_MATCHES else "tested on"
        print(f"{m['id']}  {m['date']}  {m['home']} v {m['away']}  (the map was {kind} it)")


def _check(args) -> None:
    from .checks import as_text, run_checks
    print(f"Recomputing the test on {len(TEST_MATCHES)} matches the map never saw "
          "(the first time, this downloads about 900 MB) ...", file=sys.stderr)
    result = run_checks(jobs=args.jobs)
    print(as_text(result))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")


def _fit(args) -> None:
    from .possessions import match_possessions, stack
    from .valuemap import ValueMap
    ids = [int(m) for m in args.match] or list(FIT_MATCHES)
    data = stack([match_possessions(load_match(m)) for m in ids]).rows
    info = {"matches": ids, "possessions": int(data.log_danger.size),
            "outcome": "log of the highest EPV the opponent reaches in the next 8 s",
            "unit": "log danger per defender"}
    ValueMap.fit(data, info=info).save(args.out or "valuemap.json")
    print(f"learned from {len(data)} possessions in {len(ids)} matches: "
          f"{args.out or 'valuemap.json'}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="othernine", description="After you lose the ball: whose "
                                     "run home matters most, and did he make it?")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name, run, text, *options):
        p = sub.add_parser(name, help=text, description=text)
        for flags, kw in options:
            p.add_argument(*flags, **kw)
        p.set_defaults(run=run)

    out = (("-o", "--out"), dict(help="file to write"))
    show = (("--open",), dict(action="store_true", help="open it in the browser"))
    add("demo", _demo, "the match review for an invented match; downloads nothing", out, show)
    add("review", _review, "the match review for SkillCorner Open Data matches",
        (("match",), dict(nargs="+", help="match id, e.g. 1927964")), out, show)
    add("matches", _matches, "list the open matches")
    add("check", _check, "recompute every number of the test",
        (("-j", "--jobs"), dict(type=int, default=4)), out)
    add("fit", _fit, "learn a value map from matches of your choice",
        (("match",), dict(nargs="*", help="match ids (default: the ten fitting matches)")), out)
    args = parser.parse_args(argv)
    args.run(args)


if __name__ == "__main__":
    main()
