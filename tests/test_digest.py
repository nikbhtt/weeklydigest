from datetime import date

import pytest

from weeklydigest.digest import build_digest, merge_duplicates, week_window
from weeklydigest.parse import Item, load_updates


def item(text, cat="done", day=date(2026, 12, 15), author="a", tickets=(), src="f.md", line=1):
    return Item(text=text, category=cat, project="p", author=author, day=day, source=src, line=line,
                tickets=list(tickets))


def test_week_window_iso_weeks():
    assert week_window("2026-W51") == (date(2026, 12, 14), date(2026, 12, 20))
    assert week_window("2027-w1") == (date(2027, 1, 4), date(2027, 1, 10))
    with pytest.raises(ValueError):
        week_window("Dec week 3")


def test_near_duplicates_merge_and_keep_every_source():
    entries = merge_duplicates([
        item("Shipped idempotent payment retries to production", author="meera", src="a.md", line=3),
        item("Shipped idempotent payment retries to production (PAY-212) with zero duplicate charges",
             author="arjun", tickets=["PAY-212"], src="b.md", line=7),
        item("Fixed rounding bug on INR orders", author="meera", src="a.md", line=4),
    ])
    assert len(entries) == 2
    merged = entries[0]
    assert merged.authors == ["meera", "arjun"]
    assert merged.sources == ["a.md:3", "b.md:7"]
    assert "PAY-212" in merged.text  # longer, more detailed wording wins


def test_same_words_in_different_categories_do_not_merge():
    entries = merge_duplicates([item("Refunds API", "done"), item("Refunds API", "next")])
    assert len(entries) == 2


def test_shared_ticket_merges_reworded_items():
    entries = merge_duplicates([
        item("Closed DATA-88 duplicate customer ids", tickets=["DATA-88"]),
        item("DATA-88 fixed: CRM export no longer has duplicate customers", tickets=["DATA-88"]),
    ])
    assert len(entries) == 1


def test_example_week_digest():
    from tests.conftest import EXAMPLES
    updates, warnings = load_updates(EXAMPLES)
    d = build_digest(updates, *week_window("2026-W51"), warnings=warnings)
    assert d.stats["files"] == 5
    assert d.stats["authors"] == ["Arjun", "Li", "Meera", "Sana"]
    assert d.stats["duplicates_merged"] == 1
    # A blocker first reported in week 50 is aged from that earlier file and flagged stale.
    oldest = d.blockers[0]
    assert "sandbox credentials" in oldest.text
    assert oldest.first_day == date(2026, 12, 9) and oldest.open_days == 11
    assert d.stats["stale_blockers"] == 1
    # Shipped work with impact outranks routine items.
    top_texts = " ".join(e.text for e in d.highlights[:3])
    assert "Released app version 3.4" in top_texts and "idempotent payment retries" in top_texts
    assert all(e.category in ("done", "note") for e in d.highlights)
    # Last week's items stay out of this week's digest.
    assert not any("Added idempotency keys" in e.text for e in d.all_entries())


def test_empty_week_and_bad_window():
    d = build_digest([], date(2026, 1, 5), date(2026, 1, 11))
    assert d.stats["entries"] == 0 and d.blockers == []
    with pytest.raises(ValueError):
        build_digest([], date(2026, 1, 11), date(2026, 1, 5))
