from datetime import date

from app.breakdown import break_down
from app.planning import plan_dates, streak

TODAY = date(2026, 12, 14)


def test_plan_ends_day_before_due():
    days = plan_dates(5, TODAY, date(2026, 12, 20))
    assert days[0] == TODAY
    assert days[-1] == date(2026, 12, 19)
    assert days == sorted(days)


def test_plan_due_tomorrow_or_overdue_is_all_today():
    assert plan_dates(3, TODAY, date(2026, 12, 15)) == [TODAY] * 3
    assert plan_dates(3, TODAY, date(2026, 12, 1)) == [TODAY] * 3


def test_plan_without_due_date_is_one_per_day():
    assert plan_dates(3, TODAY, None) == [date(2026, 12, 14), date(2026, 12, 15), date(2026, 12, 16)]


def test_plan_single_step_lands_before_due():
    assert plan_dates(1, TODAY, date(2026, 12, 20)) == [date(2026, 12, 19)]


def test_plan_empty():
    assert plan_dates(0, TODAY, None) == []


def test_streak_counts_consecutive_days():
    days = {date(2026, 12, 12), date(2026, 12, 13), date(2026, 12, 14)}
    assert streak(days, TODAY) == 3


def test_streak_survives_an_idle_today_but_not_a_gap():
    assert streak({date(2026, 12, 13), date(2026, 12, 12)}, TODAY) == 2
    assert streak({date(2026, 12, 12)}, TODAY) == 0
    assert streak(set(), TODAY) == 0


def first_step_kind(title):
    from app.breakdown import TEMPLATES
    steps = break_down(title)
    return next(k for k, (_, t) in TEMPLATES.items() if t == steps) if steps != break_down("zzz") else "default"


def test_breakdown_detects_computer_engineering_coursework():
    cases = {
        "Verilog lab 3": "hardware",
        "Arduino sensor circuit": "hardware",
        "ECE 2300 Lab 5 report": "lab_report",
        "Fix segfault in linked list": "debugging",
        "Data structures lab 4": "coding",
        "Operating systems project 2": "coding",
        "Compilers assignment 3": "coding",
        "Discrete math problem set 6": "problem_set",
        "HW 7": "problem_set",
        "Group project milestone": "group",
        "Digital logic midterm": "hardware",
        "Midterm exam study": "exam",
        "English essay draft": "writing",
        "Read chapter 9": "reading",
        "Discrete math pset 6 (propositional logic)": "problem_set",
        "Final project": "project",
        "Final paper": "writing",
        "Chapter 5 reading quiz": "reading",
        "Data structures midterm": "exam",
        "Linux post-install lab": "coding",
        "Write a paper on test anxiety": "writing",
        "Post-lab discussion post": "discussion",
        "Final essay on Bill Gates": "writing",
        "Something unusual": "default",
    }
    for title, kind in cases.items():
        assert first_step_kind(title) == kind, title


def test_every_template_starts_small_and_is_nonempty():
    from app.breakdown import TEMPLATES
    for kind, (_, steps) in TEMPLATES.items():
        assert 4 <= len(steps) <= 9, kind
        assert all(len(t) <= 300 for t in steps), kind


def test_forced_kind_overrides_guess():
    assert break_down("English essay", kind="hardware") != break_down("English essay")
    import pytest
    with pytest.raises(ValueError):
        break_down("x", kind="nope")
