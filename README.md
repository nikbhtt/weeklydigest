# weeklydigest

Turn a folder of team updates (stand-up notes, project status files, changelog snippets) into a one-page weekly digest that a manager can read in two minutes: highlights, blockers with how long they have been open, decisions, next steps, and a per-project breakdown, with every line traced back to the file and line it came from.

It has zero runtime dependencies. The summary is extractive by default, so it needs no API key. If you plug in an LLM, its summary is accepted only when every sentence cites real item numbers; otherwise the tool falls back to the extractive summary and says why.

## The problem

Weekly status updates pile up as separate notes from separate people. Someone then spends an hour on Friday copying them into a summary. That person:

- misses the same work reported twice by two people;
- loses track of a blocker that has been "still waiting" for three weeks;
- sometimes writes things nobody actually reported.

`weeklydigest` does the merge and the bookkeeping, and keeps every claim tied to a source.

## Quick start

```bash
pip install git+https://github.com/nikbhtt/weeklydigest
weeklydigest examples/updates --week 2026-W51            # markdown to stdout
weeklydigest examples/updates --week 2026-W51 --format html --out digest.html
weeklydigest updates/ --since 2026-12-14 --until 2026-12-20 --format json
```

See [examples/digest-2026-W51.md](examples/digest-2026-W51.md) for the output on the bundled sample updates.

## Input format

Any `.md`, `.txt` or `.markdown` file under the folder, searched recursively.

| What | Where it comes from |
| --- | --- |
| Date | `date:` in front matter, otherwise a `YYYY-MM-DD` in the file name. Files with neither are skipped with a warning, never guessed from file times. |
| Author | `author:` in front matter, otherwise the name part of the file name (`2026-12-16-sana-iyer.md` gives Sana Iyer). |
| Project | `project:` in front matter, otherwise the sub-folder name, otherwise `general`. |
| Category | The heading above the line (`## Done`, `**Blockers**`, `## Next week`, ...) or an inline prefix (`Blocked:`, `Decision:`, `Next:`). |

Bullets, numbered lists, task-list checkboxes and plain lines all count as items. Ticket keys (`PAY-212`) and `@mentions` are extracted.

## What it does

1. **Window.** Pick an ISO week (`--week 2026-W51`) or a date range.
2. **Merge duplicates.** Near-identical items in the same category are merged. Similarity is Jaccard on content words, or containment when one item is a fuller rewording of the other, or a shared ticket key. The most detailed wording is kept, with all authors and sources.
3. **Rank highlights.** Distinctive words (TF-IDF), impact words (shipped, released, fixed, incident ...), concrete numbers and items reported by more than one person score higher.
4. **Age blockers.** Each blocker is matched against blockers in earlier files (by wording or ticket key) to find when it was first reported. Blockers open for 7 days or more are flagged as stale.
5. **Summarise.**
   - The extractive summary is the default.
   - Optionally, an LLM summary can replace it, under a citation check. The prompt lists numbered items. Every sentence in the answer must cite item numbers that exist. If the answer is empty, has an uncited sentence or cites an unknown item, it is rejected.
6. **Render.**
   - Markdown, with a sources section.
   - Inline-styled HTML that pastes into an email.
   - JSON for other tools.

## Options

| Option | Meaning |
| --- | --- |
| `--week 2026-W51` / `--since` `--until` | Window. Default: the 7 days ending today. |
| `--format md\|html\|json` | Output format. |
| `--out FILE` | Write to a file instead of stdout. |
| `--top N` | Number of highlights (default 5). |
| `--llm none\|stub\|openai` | Summary writer. `openai` works with any OpenAI-compatible endpoint (OpenAI, a company gateway, Ollama, vLLM) via `WEEKLYDIGEST_BASE_URL`, `WEEKLYDIGEST_MODEL` and `WEEKLYDIGEST_API_KEY`. |
| `--fail-on-stale DAYS` | Exit 1 if any blocker has been open at least DAYS. Useful in a scheduled job. |

Exit codes: `0` ok, `1` stale blocker gate tripped, `2` bad input.

## Scheduling

[docs/scheduled-digest.yml](docs/scheduled-digest.yml) is a GitHub Actions workflow that builds the digest every Friday and keeps it as an artifact. A cron line works too:

```cron
30 17 * * 5  weeklydigest ~/team-updates --week "$(date +\%G-W\%V)" --format html --out ~/digest.html
```

## Design choices

- **Traceability over fluency.** Every digest line carries a reference to `file:line`. The LLM is optional and must cite those references, so a manager can check any sentence.
- **No silent guessing.** Undated files are reported, not dated by modification time. A failing or ungrounded LLM call falls back to the extractive summary and leaves a warning in the output.
- **Zero dependencies.** It runs anywhere Python 3.10+ runs, including locked-down laptops and CI images.

## Limits

- Category detection relies on headings and prefixes. Free-form prose without them lands in "Notes".
- Duplicate detection is lexical. Two very differently worded reports of the same work, with no shared ticket key, stay separate.
- The extractive ranking is a heuristic, not a model of importance.

## Tests

```bash
pip install -e ".[dev]" && pytest -q
```

The 15 tests cover:

- parsing, including front matter, file-name metadata, inline prefixes and line numbers;
- duplicate merging, ticket-based merging and keeping categories apart;
- ISO week windows;
- blocker ageing across weeks;
- citation validation, and fallback when the LLM fails;
- HTML escaping;
- CLI exit codes.

The sample updates in `examples/` are synthetic.

## License

MIT
