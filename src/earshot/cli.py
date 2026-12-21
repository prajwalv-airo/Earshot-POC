"""Command line: 'earshot check PACK' and 'earshot counts PACK'."""

from __future__ import annotations

import argparse
from pathlib import Path

from earshot.check import check_pack
from earshot.counts import count_pack, load_targets


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="earshot", description="Tools for mock data packs.")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="find mistakes in a pack")
    counts = commands.add_parser("counts", help="compare a pack with its targets")
    for command in (check, counts):
        command.add_argument("pack", type=Path, help="pack folder, such as packs/sample")
    args = parser.parse_args(argv)

    if args.command == "check":
        problems = check_pack(args.pack)
        for problem in problems:
            print(f"{problem.where}: {problem.what}")
        print(f"{len(problems)} problem(s) found in {args.pack}")
        return 1 if problems else 0

    have, targets = count_pack(args.pack), load_targets(args.pack)
    print(f"{'':44}{'have':>6}{'target':>8}")
    for name in [*targets, *sorted(have.keys() - targets.keys())]:
        print(f"{name:44}{have[name]:>6}{targets.get(name, '-'):>8}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
