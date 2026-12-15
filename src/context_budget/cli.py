"""Command line interface for context-budget."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .core import ScanReport, scan_paths


def _report_dict(report: ScanReport, budget: int | None) -> dict:
    total = report.total_tokens or 1
    return {
        "total_tokens_estimate": report.total_tokens,
        "budget": budget,
        "over_budget": bool(budget and report.total_tokens > budget),
        "wasted_duplicate_tokens_estimate": report.wasted_tokens,
        "near_duplicate_check_truncated": report.near_dup_truncated,
        "files": [
            {
                "path": f.path,
                "tokens_estimate": f.tokens,
                "share_percent": round(100 * f.tokens / total, 1),
                "chars": f.chars,
                "lines": f.lines,
                "sections": [
                    {"heading": s.heading, "tokens_estimate": s.tokens}
                    for s in sorted(f.sections, key=lambda s: s.tokens,
                                    reverse=True)
                ],
            }
            for f in report.files
        ],
        "duplicates": [
            {
                "kind": d.kind,
                "similarity": d.similarity,
                "tokens_per_copy_estimate": d.tokens,
                "wasted_tokens_estimate": d.wasted_tokens,
                "locations": [{"file": f, "line": ln} for f, ln in d.locations],
                "preview": d.preview,
            }
            for d in report.duplicates
        ],
    }


def _print_text(report: ScanReport, budget: int | None, top: int) -> None:
    total = report.total_tokens or 1
    print("Context budget scan (token counts are heuristic estimates, "
          "not a real tokenizer)")
    print()
    print(f"{'tokens~':>8}  {'share':>6}  file")
    for f in report.files:
        print(f"{f.tokens:>8}  {100 * f.tokens / total:>5.1f}%  {f.path}")
    print(f"{report.total_tokens:>8}  {'100.0%':>6}  TOTAL "
          f"({len(report.files)} files)")
    if budget:
        if report.total_tokens > budget:
            print(f"\nOVER BUDGET: {report.total_tokens} > {budget} "
                  f"(+{report.total_tokens - budget})")
        else:
            print(f"\nWithin budget: {report.total_tokens} / {budget} "
                  f"({100 * report.total_tokens / budget:.1f}% used)")

    sections = [s for f in report.files for s in f.sections]
    sections.sort(key=lambda s: s.tokens, reverse=True)
    if sections:
        print(f"\nLargest sections (top {min(top, len(sections))}):")
        for s in sections[:top]:
            print(f"  {s.tokens:>7}  {s.file}  # {s.heading}")

    if report.duplicates:
        print(f"\nDuplicated paragraphs "
              f"(~{report.wasted_tokens} tokens wasted per session):")
        for d in report.duplicates:
            locs = ", ".join(f"{f}:{ln}" for f, ln in d.locations)
            sim = "" if d.kind == "exact" else f", similarity {d.similarity}"
            print(f"  [{d.kind}{sim}] ~{d.tokens} tokens x{len(d.locations)}"
                  f"  {locs}")
            print(f"      {d.preview}...")
    else:
        print("\nNo duplicated paragraphs found.")
    if report.near_dup_truncated:
        print("Note: near-duplicate check was capped (too many paragraphs); "
              "exact duplicates were still checked for all.")


def _cmd_scan(args: argparse.Namespace) -> int:
    try:
        report = scan_paths(args.paths, min_dup_chars=args.min_dup_chars)
    except FileNotFoundError as exc:
        print(f"error: path not found: {exc}", file=sys.stderr)
        return 2
    if not report.files:
        print("No instruction files found. Pass paths explicitly, or run "
              "in a repo with AGENTS.md / CLAUDE.md / skills/*/SKILL.md.",
              file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(_report_dict(report, args.budget),
                         ensure_ascii=False, indent=2))
    else:
        _print_text(report, args.budget, args.top)
    if args.budget and report.total_tokens > args.budget:
        if args.strict:
            return 1
        print("warning: over budget (use --strict to fail)", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="context-budget",
        description="Estimate how much context your agent instruction "
                    "files (AGENTS.md, CLAUDE.md, SKILL.md, ...) consume, "
                    "find the largest sections and duplicated paragraphs.")
    parser.add_argument("--version", action="version",
                        version=f"context-budget {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="scan instruction files")
    scan.add_argument("paths", nargs="*",
                      help="files or directories (recursive *.md); default: "
                           "AGENTS.md, CLAUDE.md, .cursor/rules, "
                           "skills/*/SKILL.md if present")
    scan.add_argument("--budget", type=int,
                      help="token budget for the total, e.g. 8000")
    scan.add_argument("--strict", action="store_true",
                      help="exit 1 when over --budget (for CI)")
    scan.add_argument("--json", action="store_true", help="JSON report")
    scan.add_argument("--top", type=int, default=10,
                      help="largest sections to show (default 10)")
    scan.add_argument("--min-dup-chars", type=int, default=60,
                      help="minimum normalized paragraph length for "
                           "duplicate detection (default 60)")
    scan.set_defaults(func=_cmd_scan)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
