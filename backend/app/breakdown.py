"""Rule-based assignment breakdown.

No external API: free to run and deterministic. The first step is always tiny on
purpose, because starting is the hard part for procrastinators.
"""

import re

# kind -> (pattern, steps). Auto-detection takes the first match, so order matters:
# specific engineering kinds come before generic ones like "report" or "project".
TEMPLATES: dict[str, tuple[str, list[str]]] = {
    "lab_report": (
        r"\blabs?\b.{0,15}\b(report|write-?up)\b|\bwrite-?up\b",
        [
            "Open a doc and paste in the lab handout's required sections as headings",
            "Gather your raw data, screenshots, waveforms or code output in one folder",
            "Make the tables and graphs, with labeled axes and units",
            "Write the procedure and results sections from your notes",
            "Write the analysis: what the data shows, and where it differs from theory or expected values",
            "Write the conclusion and answer the handout's questions",
            "Proofread and check formatting, then submit",
        ],
    ),
    "hardware": (
        r"\b(circuits?|breadboard|verilog|vhdl|fpga|arduino|microcontrollers?|embedded|raspberry pi|pcb|schematic|digital logic|logic (gates?|circuits?|design)|multisim|spice|oscilloscope|hardware|assembly|mips|arm (assembly|cortex)|risc|timing diagrams?|sensors?)\b",
        [
            "Reread the spec and write down the inputs, outputs, and what 'working' looks like",
            "Sketch the schematic, block diagram, or truth table by hand",
            "Build or write the smallest piece and check it in isolation (one gate, one LED, one module)",
            "Simulate it or run it, and compare against your expected values",
            "Add the next piece and test again before moving on",
            "Debug anything that doesn't match, changing one thing at a time",
            "Capture waveforms, screenshots, or photos as proof it works",
            "Clean up, write notes, and submit",
        ],
    ),
    "debugging": (
        r"\b(debug|debugging|bugs?|segfault|fix(es)?|broken|crash(es)?)\b",
        [
            "Reproduce the problem and write down exactly what you did and what went wrong",
            "Read the error message or failing test out loud, then find the line it points to",
            "Write down your guess about the cause",
            "Add a print or breakpoint to check that guess",
            "Make one small fix and rerun",
            "Run all the tests to make sure nothing else broke",
            "Commit with a message that says what was wrong",
        ],
    ),
    "group": (
        r"\b(group|team|partner)\b",
        [
            "Message your group: who is doing what, and by when",
            "Write down the deliverables and split them into pieces with owners",
            "Set up the shared repo or doc and make sure everyone has access",
            "Do your own piece in small chunks and push early",
            "Merge everyone's work and fix what breaks",
            "Do a full run-through together before the deadline",
            "Submit and confirm that it went through",
        ],
    ),
    "problem_set": (
        r"\b(problem sets?|pset|worksheet|homework|hw ?\d*|problems?|proofs?|derive|discrete|calculus|physics|statics|signals?)\b",
        [
            "Open the problem set and skim all the problems; star the easiest two",
            "Attempt the easiest problem with no notes for 10 minutes",
            "Do the rest in order of difficulty, writing every step",
            "For stuck problems, find the matching example in your notes or textbook",
            "Go back to the hardest ones; if still stuck, write down your best attempt and a question for office hours",
            "Check answers against the solutions or by plugging values back in",
            "Neaten the work and submit",
        ],
    ),
    "coding": (
        r"(?<!pre-)(?<!post-)\b(lab|labs|programs?|programming|coding|code|implement|assignment \d+|project \d+|data structures?|algorithms?|compilers?|operating systems?|os|kernel|database|sql|api|web ?app|sockets?|networks?|networking|c\+\+|python|java|rust)\b",
        [
            "Read the instructions once and write down what the finished program must do",
            "Create the repo or files and make sure a 'hello world' builds and runs",
            "Write function signatures or stubs for each part, without filling them in",
            "Get the easiest part fully working and commit",
            "Work through the remaining parts one at a time, testing after each",
            "Test edge cases: empty input, large input, bad input",
            "Clean up, add comments and a README, and run your tests one last time",
            "Re-read the instructions against your work, then submit",
        ],
    ),
    "exam": (
        r"\b(exams?|midterms?|studying|study)\b|\bfinals?\b(?! (paper|project|report|presentation|essay|lab))|(?<!reading )\b(quiz|test)\b(?! (report|case|bench|anxiety|scores?|plan|suite|automation))",
        [
            "Gather the syllabus, notes, slides and old homework in one place",
            "List every topic that could be covered",
            "Mark each topic: confident, shaky, or lost",
            "Study the 'lost' topics for 25 minutes, then take a 5 minute break",
            "Redo old homework and practice problems for the 'shaky' topics, without looking at the solutions",
            "Do a timed practice run without notes",
            "Review mistakes and make a one-page summary sheet",
        ],
    ),
    "reading": (
        r"\b(read|reading|chapter|article|book|datasheet|paper review)\b",
        [
            "Open the reading and skim the headings and summary for 5 minutes",
            "Write down 2 questions you want the reading to answer",
            "Read the first section and highlight as you go",
            "Finish the rest in short chunks, taking a note per section",
            "Write a 3-sentence summary in your own words",
        ],
    ),
    "presentation": (
        r"\b(presentation|slides|speech|pitch|poster|demo)\b",
        [
            "Write the one sentence you want the audience to remember",
            "List the 3-5 points that support it",
            "Make one slide per point with a rough title only",
            "Fill in the content, keeping text short",
            "Practice out loud once, timing yourself",
            "Fix the roughest parts and practice again",
        ],
    ),
    "discussion": (
        r"\b(discussion|forum|response|reply|journal)\b",
        [
            "Reread the prompt and write down what it's asking in your own words",
            "Write a rough answer in 3-4 sentences",
            "Add one specific example or quote",
            "Proofread and post",
        ],
    ),
    "writing": (
        r"\b(essay|paper|report|reflection|analysis|memo)\b",
        [
            "Open a blank document and write the title and one sentence about your main point",
            "List 3-5 bullet points you want to make",
            "Find or reread the 2-3 sources you'll use and jot down quotes",
            "Write a rough outline (intro, body sections, conclusion)",
            "Write the ugliest possible first draft of the body, without stopping to edit",
            "Write the introduction and conclusion",
            "Edit for structure, then proofread out loud",
            "Check formatting and citations, then submit",
        ],
    ),
    "project": (
        r"\b(project|portfolio)\b",
        [
            "Write down the deliverables and the due date",
            "Break the project into 3-5 parts and order them",
            "Do the smallest useful version of part one",
            "Finish the remaining parts one by one",
            "Test or review everything together",
            "Polish and submit",
        ],
    ),
}

# Exam words beat topic words ("Data structures midterm" is exam study, not coding).
_ORDER = ["lab_report", "hardware", "debugging", "group", "problem_set", "exam", "coding",
          "reading", "presentation", "discussion", "writing", "project"]
assert set(_ORDER) == set(TEMPLATES)
TEMPLATES = {k: TEMPLATES[k] for k in _ORDER}

KINDS = list(TEMPLATES)

DEFAULT = [
    "Reread the instructions and write down exactly what needs to be turned in",
    "Spend 10 minutes on the easiest piece to build momentum",
    "Work through the rest in 25 minute focus blocks",
    "Review your work against the instructions",
    "Submit",
]


def break_down(title: str, notes: str = "", kind: str | None = None) -> list[str]:
    """Steps for an assignment. `kind` forces a template; otherwise it's guessed from the text."""
    if kind is not None:
        if kind not in TEMPLATES:
            raise ValueError(f"unknown kind: {kind}")
        return list(TEMPLATES[kind][1])
    text = f"{title} {notes}".lower()
    for pattern, steps in TEMPLATES.values():
        if re.search(pattern, text):
            return list(steps)
    return list(DEFAULT)
