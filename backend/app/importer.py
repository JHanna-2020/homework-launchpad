"""Turn pasted text (a syllabus schedule, a list from a class page) into assignments.

One assignment per line. A date and an optional time are recognised anywhere in the line and
removed from the title:  "Lab 3 due Fri 11:59pm", "12/18 Problem set 4", "Midterm - Dec 9".
No date is fine: the assignment is added without a due date. Rule-based, runs offline.
"""
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

MAX_LINES = 40

MONTHS = {
    m: i + 1
    for i, m in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
    )
}
WEEKDAYS = {d: i for i, d in enumerate(["mon", "tue", "wed", "thu", "fri", "sat", "sun"])}

_MONTH = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_ORD = r"(?:st|nd|rd|th)?"
RE_NUMERIC = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])")
RE_MONTH_DAY = re.compile(rf"\b{_MONTH}\.?\s+(\d{{1,2}}){_ORD}\b(?:,?\s+(20\d\d))?", re.I)
RE_DAY_MONTH = re.compile(rf"\b(\d{{1,2}}){_ORD}\s+{_MONTH}\b\.?(?:,?\s+(20\d\d))?", re.I)
RE_WEEKDAY = re.compile(
    r"\b(?:(next)\s+)?(mon(?:day)?|tue(?:s|sday)?|wed(?:nesday)?|thu(?:r|rs|rsday)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)\b\.?",
    re.I,
)
# A weekday written next to a numeric or month date ("Fri 12/18") belongs to that date.
RE_WEEKDAY_BEFORE = re.compile(r"\b(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*\.?,?\s*$", re.I)
RE_RELATIVE = re.compile(r"\b(today|tonight|tomorrow)\b", re.I)
RE_TIME = re.compile(r"\b(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", re.I)
RE_BULLET = re.compile(r"^\s*(?:[-*•]+|\d+[.)])\s+")
RE_LEAD_WORDS = re.compile(r"^\W*(?:due|by|on)\b\W*", re.I)
RE_TRAIL_WORDS = re.compile(r"\W*\b(?:due|by|on|at|before|until)\b\W*$", re.I)


@dataclass
class Parsed:
    title: str
    due: datetime | None  # local wall-clock time; the caller converts to UTC


def _month(name: str) -> int:
    return MONTHS[name.lower()[:3]]


def _year_for(month: int, day: int, explicit: str | None, today: date) -> date | None:
    try:
        if explicit:
            y = int(explicit)
            return date(y + 2000 if y < 100 else y, month, day)
        d = date(today.year, month, day)
        # Dates more than two months in the past are next year's (a spring list pasted in December).
        return d.replace(year=d.year + 1) if d < today - timedelta(days=60) else d
    except ValueError:
        return None


def _find_date(line: str, today: date) -> tuple[date | None, tuple[int, int] | None]:
    """The first date mentioned and the character span it occupies."""
    for rx, kind in ((RE_NUMERIC, "num"), (RE_MONTH_DAY, "md"), (RE_DAY_MONTH, "dm")):
        m = rx.search(line)
        if not m:
            continue
        if kind == "num":
            mon, day, yr = int(m.group(1)), int(m.group(2)), m.group(3)
        elif kind == "md":
            mon, day, yr = _month(m.group(1)), int(m.group(2)), m.group(3)
        else:
            mon, day, yr = _month(m.group(2)), int(m.group(1)), m.group(3)
        d = _year_for(mon, day, yr, today)
        if d:
            return d, m.span()
    m = RE_RELATIVE.search(line)
    if m:
        offset = 1 if m.group(1).lower() == "tomorrow" else 0
        return today + timedelta(days=offset), m.span()
    m = RE_WEEKDAY.search(line)
    if m:
        target = WEEKDAYS[m.group(2).lower()]
        ahead = (target - today.weekday()) % 7
        if m.group(1):  # "next fri" is never today
            ahead = ahead or 7
        return today + timedelta(days=ahead), m.span()
    return None, None


def _find_time(line: str) -> tuple[time | None, tuple[int, int] | None]:
    m = RE_TIME.search(line)
    if not m:
        return None, None
    hour, minute, ampm = int(m.group(1)), int(m.group(2) or 0), m.group(3).lower()
    if not (1 <= hour <= 12 and minute < 60):
        return None, None
    hour = hour % 12 + (12 if ampm == "pm" else 0)
    return time(hour, minute), m.span()


def parse_lines(text: str, today: date) -> list[Parsed]:
    out: list[Parsed] = []
    for raw in text.splitlines():
        line = RE_BULLET.sub("", raw).strip()
        if not line:
            continue
        d, span = _find_date(line, today)
        if span:
            lead = RE_WEEKDAY_BEFORE.search(line[: span[0]])
            if lead and RE_WEEKDAY.fullmatch(lead.group(0).strip(" ,")):
                span = (lead.start(), span[1])
        t, t_span = _find_time(line)
        # Remove the later span first so the earlier one's offsets stay valid.
        for s in sorted([x for x in (span, t_span) if x], reverse=True):
            line = line[: s[0]] + " " + line[s[1] :]
        title = re.sub(r"\s+", " ", line).strip(" \t-–—:,;|()[]")
        title = RE_TRAIL_WORDS.sub("", RE_LEAD_WORDS.sub("", title)).strip(" \t-–—:,;|()[]")
        if not title:
            continue
        due = datetime.combine(d, t or time(23, 59)) if d else None
        out.append(Parsed(title=title[:200], due=due))
        if len(out) >= MAX_LINES:
            break
    return out
