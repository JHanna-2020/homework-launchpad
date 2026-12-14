"""Rule-based assignment breakdown.

No external API: free to run and deterministic. The first step is always tiny on
purpose, because starting is the hard part for procrastinators.
"""

import re

# (pattern, steps). First match wins, so order matters.
TEMPLATES: list[tuple[str, list[str]]] = [
    (r"\b(essay|paper|report|reflection|write-?up|analysis|memo)\b", [
        "Open a blank document and write the title and one sentence about your main point",
        "List 3-5 bullet points you want to make",
        "Find or reread the 2-3 sources you'll use and jot down quotes",
        "Write a rough outline (intro, body sections, conclusion)",
        "Write the ugliest possible first draft of the body, without stopping to edit",
        "Write the introduction and conclusion",
        "Edit for structure, then proofread out loud",
        "Check formatting and citations, then submit",
    ]),
    (r"\b(lab|programming|coding|code|program|homework \d+|hw ?\d+|assignment \d+)\b", [
        "Read the instructions once and write down what the finished result must do",
        "Set up the project or file and make sure it runs, even if it does nothing",
        "Solve the easiest part first and get one thing working",
        "Work through the remaining parts one at a time, testing after each",
        "Test edge cases and fix what breaks",
        "Clean up the code and add comments",
        "Re-read the instructions against your work, then submit",
    ]),
    (r"\b(exam|test|midterm|final|quiz|study)\b", [
        "Gather the syllabus, notes and slides in one place",
        "List every topic that could be covered",
        "Mark each topic: confident, shaky, or lost",
        "Study the 'lost' topics for 25 minutes, then take a 5 minute break",
        "Do practice problems or flashcards for the 'shaky' topics",
        "Do a timed practice run without notes",
        "Review mistakes and make a one-page summary sheet",
    ]),
    (r"\b(read|reading|chapter|article|book)\b", [
        "Open the reading and skim the headings and summary for 5 minutes",
        "Write down 2 questions you want the reading to answer",
        "Read the first section and highlight as you go",
        "Finish the rest in short chunks, taking a note per section",
        "Write a 3-sentence summary in your own words",
    ]),
    (r"\b(presentation|slides|speech|pitch|poster)\b", [
        "Write the one sentence you want the audience to remember",
        "List the 3-5 points that support it",
        "Make one slide per point with a rough title only",
        "Fill in the content, keeping text short",
        "Practice out loud once, timing yourself",
        "Fix the roughest parts and practice again",
    ]),
    (r"\b(discussion|post|response|reply|journal)\b", [
        "Reread the prompt and write down what it's asking in your own words",
        "Write a rough answer in 3-4 sentences",
        "Add one specific example or quote",
        "Proofread and post",
    ]),
    (r"\b(project|portfolio|group)\b", [
        "Write down the deliverables and the due date",
        "Break the project into 3-5 parts and order them",
        "Do the smallest useful version of part one",
        "Finish the remaining parts one by one",
        "Test or review everything together",
        "Polish and submit",
    ]),
]

DEFAULT = [
    "Reread the instructions and write down exactly what needs to be turned in",
    "Spend 10 minutes on the easiest piece to build momentum",
    "Work through the rest in 25 minute focus blocks",
    "Review your work against the instructions",
    "Submit",
]


def break_down(title: str, notes: str = "") -> list[str]:
    text = f"{title} {notes}".lower()
    for pattern, steps in TEMPLATES:
        if re.search(pattern, text):
            return list(steps)
    return list(DEFAULT)
