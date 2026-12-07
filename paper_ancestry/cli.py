"""CLI: paper-ancestry <arXiv id | DOI | OpenAlex W-id> [--json]"""

from __future__ import annotations

import argparse
import json
import sys

from .core import analyze, normalize_work, render_text
from .openalex import OpenAlexError, fetch_paper_and_references


def load_fixture(path: str) -> tuple[dict, list[dict]]:
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    return data["paper"], data["references"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="paper-ancestry",
        description="Draw a paper's references as idea branches with stakes and blame.",
    )
    parser.add_argument("identifier", nargs="?", help="arXiv id, DOI, or OpenAlex W-id")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    parser.add_argument("--top", type=int, default=5, help="references shown per branch")
    parser.add_argument(
        "--fixture",
        metavar="FILE",
        help="offline mode: read {paper, references} JSON instead of calling OpenAlex",
    )
    args = parser.parse_args(argv)

    try:
        if args.fixture:
            raw_paper, raw_refs = load_fixture(args.fixture)
        elif args.identifier:
            raw_paper, raw_refs = fetch_paper_and_references(args.identifier)
        else:
            parser.error("give an identifier or --fixture FILE")
    except (OpenAlexError, OSError, KeyError, json.JSONDecodeError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1

    result = analyze(normalize_work(raw_paper), [normalize_work(r) for r in raw_refs])
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(render_text(result, top_refs_per_branch=args.top))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
