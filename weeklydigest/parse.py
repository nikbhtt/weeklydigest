"""Read update files (markdown or text) into dated, categorised items."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

CATEGORY_HEADINGS = {
    "done": ("done", "shipped", "completed", "wins", "this week", "progress", "released"),
    "blocker": ("blocked", "blockers", "risks", "issues", "help needed", "impediments"),
    "next": ("next", "next week", "plan", "upcoming", "todo", "to do"),
    "decision": ("decisions", "decided", "agreed"),
}
INLINE_PREFIX = {
    "blocked:": "blocker",
    "blocker:": "blocker",
    "risk:": "blocker",
    "decision:": "decision",
    "decided:": "decision",
    "next:": "next",
    "done:": "done",
}
DATE_IN_NAME = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)
HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$|^\s*\*\*(.+?)\*\*:?\s*$")
BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?(.*)$")
TICKET = re.compile(r"\b[A-Z][A-Z0-9]{1,9}-\d{1,6}\b")
MENTION = re.compile(r"(?<![\w.])@([A-Za-z][\w.-]{1,30})")


@dataclass
class Item:
    text: str
    category: str
    project: str
    author: str
    day: date
    source: str
    line: int
    tickets: list[str] = field(default_factory=list)
    mentions: list[str] = field(default_factory=list)


@dataclass
class Update:
    path: str
    author: str
    project: str
    day: date
    items: list[Item]


class UpdateError(ValueError):
    pass


def _front_matter(text: str) -> tuple[dict[str, str], str, int]:
    m = FRONT_MATTER.match(text)
    if not m:
        return {}, text, 0
    meta = {}
    for raw in m.group(1).splitlines():
        if ":" in raw:
            k, v = raw.split(":", 1)
            meta[k.strip().lower()] = v.strip().strip("'\"")
    return meta, text[m.end():], m.group(0).count("\n")


def _category_for(heading: str) -> str:
    h = heading.lower().strip(" :")
    for cat, words in CATEGORY_HEADINGS.items():
        if any(h == w or h.startswith(w + " ") or h.startswith(w + ":") for w in words):
            return cat
    return "note"


def _parse_date(value: str) -> date | None:
    m = DATE_IN_NAME.search(value or "")
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _author_from_name(stem: str) -> str:
    """'2026-12-18-sana' or 'sana-2026-12-18' -> 'Sana'."""
    rest = DATE_IN_NAME.sub("", stem).strip("-_ .")
    if not rest or not re.fullmatch(r"[A-Za-z][A-Za-z.]*(?:[-_][A-Za-z.]+)?", rest):
        return ""
    return " ".join(w.capitalize() for w in re.split(r"[-_]", rest))


def parse_update(path: Path, root: Path | None = None) -> Update:
    text = path.read_text(encoding="utf-8", errors="replace")
    meta, body, offset = _front_matter(text)
    day = _parse_date(meta.get("date", "")) or _parse_date(path.name)
    if day is None:
        raise UpdateError(f"{path.name}: no date in front matter or file name")
    rel = str(path.relative_to(root)) if root else path.name
    parent = path.parent.name if root and path.parent != root else ""
    project = meta.get("project") or parent or "general"
    author = meta.get("author") or _author_from_name(path.stem) or "unknown"

    items: list[Item] = []
    category = "note"
    for n, raw in enumerate(body.splitlines(), start=offset + 1):
        if not raw.strip():
            continue
        h = HEADING.match(raw)
        if h:
            category = _category_for(h.group(1) or h.group(2))
            continue
        b = BULLET.match(raw)
        line = (b.group(1) if b else raw).strip()
        if not line or set(line) <= set("-=*_ "):
            continue
        cat = category
        low = line.lower()
        for prefix, forced in INLINE_PREFIX.items():
            if low.startswith(prefix):
                cat = forced
                line = line[len(prefix):].strip()
                break
        if not b and cat == "note" and len(line) < 3:
            continue
        items.append(Item(
            text=line, category=cat, project=project, author=author, day=day,
            source=rel, line=n, tickets=sorted(set(TICKET.findall(line))),
            mentions=sorted(set(MENTION.findall(line))),
        ))
    return Update(path=rel, author=author, project=project, day=day, items=items)


def load_updates(folder: Path) -> tuple[list[Update], list[str]]:
    """Return parsed updates and warnings for files that could not be used."""
    updates, warnings = [], []
    files = sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in {".md", ".txt", ".markdown"})
    for p in files:
        try:
            updates.append(parse_update(p, folder))
        except UpdateError as exc:
            warnings.append(str(exc).replace(p.name, str(p.relative_to(folder)), 1))
    return updates, warnings
