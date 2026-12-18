"""weeklydigest command line."""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

from .digest import build_digest, week_window
from .parse import load_updates
from .render import to_html, to_json, to_markdown
from .summarize import OpenAICompatibleClient, StubClient, summarize

RENDER = {"md": to_markdown, "html": to_html, "json": to_json}


def _window(args) -> tuple[date, date]:
    if args.week:
        return week_window(args.week)
    end = date.fromisoformat(args.until) if args.until else date.today()
    start = date.fromisoformat(args.since) if args.since else end - timedelta(days=6)
    return start, end


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="weeklydigest", description="Turn a folder of team updates into a weekly digest.")
    p.add_argument("folder", type=Path, help="folder of .md/.txt update files (searched recursively)")
    g = p.add_argument_group("window (default: the 7 days ending today)")
    g.add_argument("--week", help="ISO week, e.g. 2026-W51")
    g.add_argument("--since", help="start date YYYY-MM-DD")
    g.add_argument("--until", help="end date YYYY-MM-DD")
    p.add_argument("--format", choices=sorted(RENDER), default="md")
    p.add_argument("--out", type=Path, help="write to this file instead of stdout")
    p.add_argument("--top", type=int, default=5, help="number of highlights (default 5)")
    p.add_argument("--llm", choices=["none", "stub", "openai"], default="none",
                   help="summary writer: none = extractive (default), stub = offline test client, "
                        "openai = any OpenAI-compatible endpoint (WEEKLYDIGEST_* env vars)")
    p.add_argument("--fail-on-stale", type=int, metavar="DAYS",
                   help="exit 1 if any blocker has been open at least this many days")
    args = p.parse_args(argv)

    if not args.folder.is_dir():
        print(f"weeklydigest: {args.folder} is not a folder", file=sys.stderr)
        return 2
    try:
        start, end = _window(args)
    except ValueError as exc:
        print(f"weeklydigest: {exc}", file=sys.stderr)
        return 2

    updates, warnings = load_updates(args.folder)
    d = build_digest(updates, start, end, top=args.top, warnings=warnings)
    client = {"none": None, "stub": StubClient(), "openai": None}[args.llm]
    if args.llm == "openai":
        client = OpenAICompatibleClient()
    summarize(d, client)

    text = RENDER[args.format](d)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
        print(f"wrote {args.out} ({d.stats['entries']} items, {d.stats['blockers']} blockers)", file=sys.stderr)
    else:
        sys.stdout.write(text)
    if args.fail_on_stale is not None and any(b.open_days >= args.fail_on_stale for b in d.blockers):
        return 1
    return 0
