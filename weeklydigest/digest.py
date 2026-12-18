"""Build the digest: pick the week, merge duplicates, rank highlights, age blockers."""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

from .parse import Item, Update

STOP = set("""a an and are as at be by for from has have in into is it its of on or our that the
this to was were will with we i you they he she not no but so than then via per""".split())
IMPACT_WORDS = {
    "shipped": 2.0, "launched": 2.0, "released": 2.0, "live": 1.5, "migrated": 1.5,
    "fixed": 1.2, "resolved": 1.2, "customer": 1.2, "customers": 1.2, "incident": 1.5,
    "outage": 1.5, "revenue": 1.5, "cost": 1.0, "saved": 1.2, "reduced": 1.2, "faster": 1.0,
    "signed": 1.5, "closed": 1.0, "completed": 1.0, "security": 1.0, "p1": 1.5,
}
NUMBER = re.compile(r"\d+(?:\.\d+)?\s*(?:%|x|ms|s|k|m|hrs?|hours|days|users|rows)?\b", re.I)
TOKEN = re.compile(r"[a-z0-9]+")


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP and len(t) > 1]


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


@dataclass
class Entry:
    """One digest line, possibly merged from several near-identical items."""
    text: str
    category: str
    project: str
    authors: list[str]
    sources: list[str]
    first_day: date
    last_day: date
    tickets: list[str]
    score: float = 0.0
    open_days: int = 0
    ref: int = 0
    items: list[Item] = field(default_factory=list, repr=False)


@dataclass
class Digest:
    start: date
    end: date
    highlights: list[Entry]
    by_project: dict[str, dict[str, list[Entry]]]
    blockers: list[Entry]
    decisions: list[Entry]
    next_up: list[Entry]
    stats: dict
    warnings: list[str]
    summary: str = ""
    summary_source: str = "extractive"

    def all_entries(self) -> list[Entry]:
        seen, out = set(), []
        for group in self.by_project.values():
            for entries in group.values():
                for e in entries:
                    if id(e) not in seen:
                        seen.add(id(e))
                        out.append(e)
        return sorted(out, key=lambda e: e.ref)


def week_window(spec: str) -> tuple[date, date]:
    """'2026-W51' -> (Monday, Sunday)."""
    m = re.fullmatch(r"(\d{4})-W(\d{1,2})", spec.strip(), re.I)
    if not m:
        raise ValueError(f"week must look like 2026-W51, got {spec!r}")
    start = date.fromisocalendar(int(m.group(1)), int(m.group(2)), 1)
    return start, start + timedelta(days=6)


def similar(a: set[str], b: set[str], threshold: float) -> bool:
    """Jaccard, or containment when one item is a fuller rewording of the other."""
    if jaccard(a, b) >= threshold:
        return True
    small = min(len(a), len(b))
    return small >= 4 and len(a & b) / small >= 0.9


def merge_duplicates(items: list[Item], threshold: float = 0.7) -> list[Entry]:
    """Greedy near-duplicate merge inside the same category."""
    entries: list[tuple[set[str], Entry]] = []
    for it in sorted(items, key=lambda i: (i.day, i.source, i.line)):
        toks = set(tokens(it.text))
        match = None
        for etoks, e in entries:
            if e.category != it.category:
                continue
            shared_ticket = set(e.tickets) & set(it.tickets)
            if similar(toks, etoks, threshold) or (shared_ticket and jaccard(toks, etoks) >= 0.15):
                match = e
                etoks |= toks
                break
        if match is None:
            e = Entry(text=it.text, category=it.category, project=it.project, authors=[it.author],
                      sources=[f"{it.source}:{it.line}"], first_day=it.day, last_day=it.day,
                      tickets=list(it.tickets), items=[it])
            entries.append((toks, e))
        else:
            match.items.append(it)
            if it.author not in match.authors:
                match.authors.append(it.author)
            match.sources.append(f"{it.source}:{it.line}")
            match.last_day = max(match.last_day, it.day)
            match.first_day = min(match.first_day, it.day)
            match.tickets = sorted(set(match.tickets) | set(it.tickets))
            if len(it.text) > len(match.text):
                match.text = it.text  # keep the most detailed wording
    return [e for _, e in entries]


def score_entries(entries: list[Entry]) -> None:
    """TF-IDF weight of distinctive words, boosted by impact words, numbers and repeats."""
    docs = [set(tokens(e.text)) for e in entries]
    df = Counter(t for d in docs for t in d)
    n = max(len(docs), 1)
    for e, toks in zip(entries, docs):
        if not toks:
            e.score = 0.0
            continue
        idf = sum(math.log((n + 1) / (df[t] + 0.5)) for t in toks) / math.sqrt(len(toks))
        impact = sum(IMPACT_WORDS.get(t, 0.0) for t in toks)
        numbers = 0.8 * min(len(NUMBER.findall(e.text)), 2)
        repeat = 0.5 * (len(e.sources) - 1)
        e.score = round(idf + impact + numbers + repeat, 3)


def age_blockers(blockers: list[Entry], history: list[Item], end: date, threshold: float = 0.6) -> None:
    """How long has each blocker been reported, looking back at earlier files too."""
    past = [i for i in history if i.category == "blocker" and i.day <= end]
    for b in blockers:
        btoks = set(tokens(b.text))
        first = b.first_day
        for it in past:
            shared = set(it.tickets) & set(b.tickets)
            if jaccard(btoks, set(tokens(it.text))) >= threshold or shared:
                first = min(first, it.day)
        b.first_day = first
        b.open_days = (end - first).days


def build_digest(updates: list[Update], start: date, end: date, top: int = 5,
                 warnings: list[str] | None = None) -> Digest:
    if end < start:
        raise ValueError("end date is before start date")
    in_window = [u for u in updates if start <= u.day <= end]
    items = [i for u in in_window for i in u.items]
    history = [i for u in updates for i in u.items]

    entries = merge_duplicates(items)
    score_entries(entries)
    for ref, e in enumerate(sorted(entries, key=lambda e: (e.first_day, e.items[0].source, e.items[0].line)), start=1):
        e.ref = ref

    by_project: dict[str, dict[str, list[Entry]]] = defaultdict(lambda: defaultdict(list))
    for e in sorted(entries, key=lambda e: e.ref):
        by_project[e.project][e.category].append(e)

    done = [e for e in entries if e.category in ("done", "note")]
    highlights = sorted(done, key=lambda e: (-e.score, e.ref))[:top]
    blockers = [e for e in entries if e.category == "blocker"]
    age_blockers(blockers, history, end)
    blockers.sort(key=lambda e: (-e.open_days, e.ref))
    decisions = sorted([e for e in entries if e.category == "decision"], key=lambda e: e.ref)
    next_up = sorted([e for e in entries if e.category == "next"], key=lambda e: e.ref)

    stats = {
        "files": len(in_window),
        "authors": sorted({u.author for u in in_window}),
        "projects": sorted(by_project),
        "items": len(items),
        "entries": len(entries),
        "duplicates_merged": len(items) - len(entries),
        "done": sum(1 for e in entries if e.category == "done"),
        "blockers": len(blockers),
        "stale_blockers": sum(1 for b in blockers if b.open_days >= 7),
    }
    return Digest(start=start, end=end, highlights=highlights,
                  by_project={p: dict(c) for p, c in sorted(by_project.items())},
                  blockers=blockers, decisions=decisions, next_up=next_up,
                  stats=stats, warnings=list(warnings or []))
