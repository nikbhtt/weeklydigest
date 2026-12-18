"""Markdown, HTML (email-ready) and JSON output."""
from __future__ import annotations

import html
import json

from .digest import Digest, Entry

CATEGORY_TITLES = [("done", "Done"), ("note", "Notes"), ("blocker", "Blocked"),
                   ("decision", "Decisions"), ("next", "Next")]
COUNT_LABEL = {"done": ("done", "done"), "note": ("note", "notes"), "blocker": ("blocker", "blockers"),
               "decision": ("decision", "decisions"), "next": ("next step", "next steps")}


def _who(e: Entry) -> str:
    return ", ".join(e.authors)


def to_markdown(d: Digest) -> str:
    s = d.stats
    out = [f"# Weekly digest: {d.start.isoformat()} to {d.end.isoformat()}", "",
           d.summary, "",
           f"_{s['files']} updates · {len(s['authors'])} people · {s['entries']} items "
           f"({s['duplicates_merged']} duplicates merged) · summary: {d.summary_source}_", ""]
    if d.highlights:
        out += ["## Highlights", ""]
        out += [f"- {e.text} ({e.project}, {_who(e)}) [{e.ref}]" for e in d.highlights]
        out.append("")
    out += ["## Blockers", ""]
    if d.blockers:
        for b in d.blockers:
            age = f" · open {b.open_days} days" if b.open_days else " · new"
            stale = " ⚠ stale" if b.open_days >= 7 else ""
            out.append(f"- {b.text} ({b.project}, {_who(b)}{age}){stale} [{b.ref}]")
    else:
        out.append("- None reported")
    out.append("")
    if d.decisions:
        out += ["## Decisions", ""] + [f"- {e.text} ({e.project}) [{e.ref}]" for e in d.decisions] + [""]
    if d.next_up:
        out += ["## Next week", ""] + [f"- {e.text} ({e.project}, {_who(e)}) [{e.ref}]" for e in d.next_up] + [""]
    out += ["## By project", ""]
    for project, cats in d.by_project.items():
        counts = ", ".join(f"{len(cats[c])} {COUNT_LABEL[c][len(cats[c]) != 1]}"
                           for c, _ in CATEGORY_TITLES if cats.get(c))
        out += [f"### {project}", "", f"_{counts}_", ""]
        for c, title in CATEGORY_TITLES:
            if c in ("done", "note") and cats.get(c):
                out += [f"- {e.text} [{e.ref}]" for e in cats[c]]
        out.append("")
    out += ["## Sources", ""]
    out += [f"[{e.ref}] {', '.join(e.sources)}" for e in d.all_entries()]
    if d.warnings:
        out += ["", "## Warnings", ""] + [f"- {w}" for w in d.warnings]
    return "\n".join(out).rstrip() + "\n"


def to_html(d: Digest) -> str:
    esc = html.escape
    s = d.stats

    def li(e: Entry, extra: str = "") -> str:
        return (f"<li>{esc(e.text)} <span style='color:#64748b'>({esc(e.project)}, {esc(_who(e))}{esc(extra)})"
                f" <sup>[{e.ref}]</sup></span></li>")

    parts = ["<!doctype html><html><head><meta charset='utf-8'>",
             f"<title>Weekly digest {d.start.isoformat()}</title></head>",
             "<body style='font-family:Segoe UI,Arial,sans-serif;max-width:720px;margin:auto;color:#0f172a'>",
             f"<h1 style='font-size:22px'>Weekly digest: {d.start.isoformat()} to {d.end.isoformat()}</h1>",
             f"<p>{esc(d.summary)}</p>",
             f"<p style='color:#64748b;font-size:13px'>{s['files']} updates · {len(s['authors'])} people · "
             f"{s['entries']} items ({s['duplicates_merged']} duplicates merged)</p>"]
    if d.highlights:
        parts += ["<h2 style='font-size:18px'>Highlights</h2><ul>"] + [li(e) for e in d.highlights] + ["</ul>"]
    parts.append("<h2 style='font-size:18px'>Blockers</h2><ul>")
    if d.blockers:
        for b in d.blockers:
            extra = f" · open {b.open_days} days" if b.open_days else " · new"
            item = li(b, extra)
            if b.open_days >= 7:
                item = item.replace("<li>", "<li style='color:#b91c1c'>", 1)
            parts.append(item)
    else:
        parts.append("<li>None reported</li>")
    parts.append("</ul>")
    if d.decisions:
        parts += ["<h2 style='font-size:18px'>Decisions</h2><ul>"] + [li(e) for e in d.decisions] + ["</ul>"]
    if d.next_up:
        parts += ["<h2 style='font-size:18px'>Next week</h2><ul>"] + [li(e) for e in d.next_up] + ["</ul>"]
    parts.append("</body></html>")
    return "\n".join(parts) + "\n"


def _entry_json(e: Entry) -> dict:
    return {"ref": e.ref, "text": e.text, "category": e.category, "project": e.project,
            "authors": e.authors, "sources": e.sources, "tickets": e.tickets,
            "first_day": e.first_day.isoformat(), "last_day": e.last_day.isoformat(),
            "score": e.score, "open_days": e.open_days}


def to_json(d: Digest) -> str:
    return json.dumps({
        "start": d.start.isoformat(), "end": d.end.isoformat(),
        "summary": d.summary, "summary_source": d.summary_source,
        "highlights": [e.ref for e in d.highlights],
        "blockers": [e.ref for e in d.blockers],
        "decisions": [e.ref for e in d.decisions],
        "next": [e.ref for e in d.next_up],
        "entries": [_entry_json(e) for e in d.all_entries()],
        "stats": d.stats, "warnings": d.warnings,
    }, indent=2) + "\n"
