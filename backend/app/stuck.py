"""Stuck rescue: when you can't start a step, say why and get a fix that matches the reason.

Most trackers answer "I didn't do it" with a red overdue badge. Procrastination research
treats it as a reaction to how a task *feels* (too big, unclear, unpleasant, or you're
simply depleted), so each reason here gets a different, concrete response. Rule-based and
free to run, like the rest of the app.
"""

import re
from collections import Counter
from dataclasses import dataclass

REASONS = ("too_big", "unclear", "dreading", "tired", "distracted")

LABELS = {
    "too_big": "It's too big",
    "unclear": "I'm not sure what to do",
    "dreading": "I'm dreading it",
    "tired": "I'm drained",
    "distracted": "I keep getting pulled away",
}


@dataclass
class Rescue:
    reason: str
    replace_original: bool
    new_steps: list[tuple[str, int]]  # (text, estimate_minutes), placed before the original
    message: str


def _short(text: str, limit: int = 90) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


_PIECE = re.compile(r"^(first half of|second half of|finish): |^just 5 minutes: begin \"(.*?)\"( and stop when the timer ends)?$", re.I)


def _base(text: str) -> str:
    """Drop 'First half of:' style prefixes so repeated splits don't nest."""
    while (m := _PIECE.match(text)):
        text = m.group(2) if m.group(2) else text[m.end():]
    return text


def rescue(reason: str, text: str, estimate: int) -> Rescue:
    """What to do about a stuck step. Raises ValueError for an unknown reason."""
    t = _short(text)
    if reason == "too_big":
        t = _base(t)
        opener = (f"Just 5 minutes: begin \"{t}\" and stop when the timer ends", min(5, estimate))
        if estimate < 20:
            parts = [opener] if estimate <= 5 else [opener, (f"Finish: {t}", estimate - 5)]
        else:
            rest = estimate - 5
            parts = [opener, (f"First half of: {t}", rest // 2), (f"Second half of: {t}", rest - rest // 2)]
        return Rescue(
            reason, True, parts,
            "Split it into smaller pieces. The first is only 5 minutes, and you're allowed to stop after it.",
        )
    if reason == "unclear":
        return Rescue(
            reason, False,
            [(f"Write one sentence on what \"done\" looks like for \"{t}\". If you can't, message a classmate or your instructor", 5)],
            "Not knowing what to do is a task of its own. Added a 5 minute step to pin it down before the real work.",
        )
    if reason == "dreading":
        return Rescue(
            reason, False,
            [(f"Set a 5 minute timer and do the worst possible version of \"{t}\". Bad is allowed", 5)],
            "Dread fades once you've touched the task. Added a 5 minute \"ugly version\" to do first.",
        )
    if reason == "tired":
        return Rescue(
            reason, False,
            [(f"Low-energy version: do 10 minutes of \"{t}\", then stop without guilt", 10)],
            "Running on empty is real. Added a 10 minute version so today still counts, with permission to stop.",
        )
    if reason == "distracted":
        return Rescue(
            reason, False,
            [(f"Phone in another room, extra tabs closed, then 10 minutes of \"{t}\"", 10)],
            "Remove the pull before you start. Added a 10 minute step that begins with setting up your space.",
        )
    raise ValueError(f"unknown reason: {reason}")


TIPS = {
    "too_big": "Steps keep feeling too big. Shrink estimates when you add your own, and aim for pieces under 25 minutes.",
    "unclear": "You often don't know what the task is asking. Reread the prompt or ask early, before the due date gets close.",
    "dreading": "You mostly stall on tasks you dislike. Do those first in a session, while you still have energy.",
    "tired": "Low energy is your most common blocker. Plan hard steps for the time of day you feel best.",
    "distracted": "Distraction is your main blocker. Try the timer with your phone out of reach.",
}


@dataclass
class Insights:
    total: int
    by_reason: dict[str, int]
    top_reason: str | None
    tip: str


def summarize(reasons: list[str]) -> Insights:
    """Counts per reason and a tip for the most common one (needs 3+ events to claim a pattern)."""
    counts = Counter(r for r in reasons if r in REASONS)
    by_reason = {r: counts.get(r, 0) for r in REASONS}
    total = sum(by_reason.values())
    if total < 3:
        return Insights(total, by_reason, None, "Tap \"Stuck?\" on any step you can't start. After a few, this shows what usually blocks you.")
    top = max(REASONS, key=lambda r: (by_reason[r], -REASONS.index(r)))
    return Insights(total, by_reason, top, TIPS[top])
