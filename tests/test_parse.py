from datetime import date

from weeklydigest.parse import load_updates, parse_update


def test_headings_bullets_and_inline_prefixes(write, tmp_path):
    p = write("billing/2026-12-15-ravi.md", """---
author: Ravi K
---
## Shipped
- [x] Released invoice PDFs v2 (BILL-41)
## Blockers
1. Waiting on legal sign-off @asha
## Notes
Decision: freeze schema changes until January
Plain paragraph about the week
""")
    u = parse_update(p, tmp_path)
    assert (u.author, u.project, u.day) == ("Ravi K", "billing", date(2026, 12, 15))
    cats = [(i.category, i.text) for i in u.items]
    assert cats == [
        ("done", "Released invoice PDFs v2 (BILL-41)"),
        ("blocker", "Waiting on legal sign-off @asha"),
        ("decision", "freeze schema changes until January"),
        ("note", "Plain paragraph about the week"),
    ]
    assert u.items[0].tickets == ["BILL-41"]
    assert u.items[1].mentions == ["asha"]
    assert u.items[0].line == 5  # line numbers count the front matter, so sources point at the real line


def test_author_and_date_from_file_name_and_bold_headings(write, tmp_path):
    p = write("2026-12-16-sana-iyer.txt", "**Done**\n- Closed DATA-88\n**Next**\n- Backfill 2024\n")
    u = parse_update(p, tmp_path)
    assert u.author == "Sana Iyer" and u.project == "general"
    assert [(i.category, i.text) for i in u.items] == [("done", "Closed DATA-88"), ("next", "Backfill 2024")]


def test_files_without_a_date_are_reported_not_guessed(write, tmp_path):
    write("team/notes.md", "- something\n")
    write("team/2026-12-15-li.md", "- ok\n")
    updates, warnings = load_updates(tmp_path)
    assert len(updates) == 1
    assert warnings == ["team/notes.md: no date in front matter or file name"]
