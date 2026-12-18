"""Write the short executive summary at the top of the digest.

The default is extractive (no network, no key). An LLM can be plugged in through
any object with ``complete(prompt) -> str``. Its answer is only accepted when every
sentence cites real item numbers like [3]; otherwise the extractive summary is used,
so a model can never slip in claims that aren't in the source updates.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from typing import Protocol

from .digest import Digest, Entry

CITE = re.compile(r"\[(\d+)\]")


class LLMClient(Protocol):
    def complete(self, prompt: str) -> str: ...


def extractive_summary(d: Digest) -> str:
    s = d.stats
    parts = [f"{s['files']} updates from {len(s['authors'])} people across {len(s['projects'])} projects."]
    if d.highlights:
        top = d.highlights[0]
        parts.append(f"Top item: {top.text.rstrip('.')} [{top.ref}].")
    if d.blockers:
        b = d.blockers[0]
        age = f", open {b.open_days} days" if b.open_days else ""
        parts.append(f"{len(d.blockers)} blocker(s); oldest: {b.text.rstrip('.')} [{b.ref}]{age}.")
    else:
        parts.append("No blockers reported.")
    if d.decisions:
        parts.append(f"{len(d.decisions)} decision(s) recorded.")
    return " ".join(parts)


def build_prompt(d: Digest, max_items: int = 60) -> str:
    lines = [
        "You write a weekly team digest for a manager.",
        "Use ONLY the numbered items below. Write 3 to 5 short sentences.",
        "End every sentence with the item numbers it is based on, like [2] or [2][5].",
        "Lead with shipped work and blockers. Do not invent numbers, names or dates.",
        f"Week: {d.start.isoformat()} to {d.end.isoformat()}",
        "",
    ]
    for e in d.all_entries()[:max_items]:
        extra = f" (open {e.open_days} days)" if e.category == "blocker" and e.open_days else ""
        lines.append(f"[{e.ref}] {e.category.upper()} | {e.project} | {', '.join(e.authors)} | {e.text}{extra}")
    return "\n".join(lines)


def validate_summary(text: str, valid_refs: set[int]) -> tuple[bool, str]:
    text = (text or "").strip()
    if not text:
        return False, "empty answer"
    sentences = [s.strip() for s in re.split(r"(?<=[.!?\]])\s+(?=[A-Z])", text) if s.strip()]
    for s in sentences:
        refs = {int(r) for r in CITE.findall(s)}
        if not refs:
            return False, f"uncited sentence: {s[:60]!r}"
        bad = refs - valid_refs
        if bad:
            return False, f"cites unknown items {sorted(bad)}"
    return True, "ok"


def summarize(d: Digest, client: LLMClient | None = None) -> Digest:
    d.summary, d.summary_source = extractive_summary(d), "extractive"
    if client is None or not d.all_entries():
        return d
    try:
        answer = client.complete(build_prompt(d))
    except Exception as exc:  # network or provider error: keep the extractive summary
        d.warnings.append(f"LLM call failed, used extractive summary: {exc}")
        return d
    ok, reason = validate_summary(answer, {e.ref for e in d.all_entries()})
    if ok:
        d.summary, d.summary_source = answer.strip(), "llm"
    else:
        d.warnings.append(f"LLM summary rejected ({reason}); used extractive summary")
    return d


class StubClient:
    """Deterministic client for tests and dry runs: cites the first two items."""

    def __init__(self, answer: str | None = None):
        self.answer = answer
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.answer is not None:
            return self.answer
        refs = re.findall(r"^\[(\d+)\]", prompt, re.M)[:2] or ["1"]
        return " ".join(f"See item [{r}]." for r in refs)


class OpenAICompatibleClient:
    """Minimal chat-completions client (OpenAI, Azure-style gateways, Ollama, vLLM).

    Reads WEEKLYDIGEST_API_KEY, WEEKLYDIGEST_BASE_URL and WEEKLYDIGEST_MODEL.
    """

    def __init__(self, base_url: str | None = None, model: str | None = None,
                 api_key: str | None = None, timeout: float = 60):
        self.base_url = (base_url or os.environ.get("WEEKLYDIGEST_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.environ.get("WEEKLYDIGEST_MODEL", "gpt-4o-mini")
        self.api_key = api_key or os.environ.get("WEEKLYDIGEST_API_KEY", "")
        self.timeout = timeout

    def complete(self, prompt: str) -> str:
        body = json.dumps({"model": self.model, "temperature": 0,
                           "messages": [{"role": "user", "content": prompt}]}).encode()
        req = urllib.request.Request(f"{self.base_url}/chat/completions", data=body, method="POST",
                                     headers={"Content-Type": "application/json",
                                              "Authorization": f"Bearer {self.api_key}"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            data = json.loads(r.read())
        return data["choices"][0]["message"]["content"]
