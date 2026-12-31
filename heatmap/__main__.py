import argparse
from datetime import date
import subprocess
from . import changeHeatmap, previewHeatmap, removeHeatmap, verify
from .layout import display, plan
from .github import initialize


def main():
    parser = argparse.ArgumentParser(description="Write text on your GitHub contribution graph.")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("init", help="create a new public canvas on a fresh installation")
    for action in ("demo", "preview", "write", "verify", "remove"):
        p = sub.add_parser(action)
        p.add_argument("year", type=int)
        if action in ("demo", "preview", "write"):
            p.add_argument("text")
    a = parser.parse_args()
    try:
        if a.action == "init":
            initialize()
        elif a.action == "demo":
            display(plan(a.year, a.text, {}, date(a.year, 1, 1), date(a.year, 12, 31)), {})
        elif a.action == "preview":
            previewHeatmap(a.year, a.text)
        elif a.action == "write":
            changeHeatmap(a.year, a.text)
        elif a.action == "remove":
            removeHeatmap(a.year)
        elif not verify(a.year):
            return 2
    except (RuntimeError, ValueError, KeyError, OSError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"Stopped: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
