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


def test_breakdown_matches_assignment_type():
    assert "outline" in " ".join(break_down("English essay draft")).lower()
    assert "practice" in " ".join(break_down("Midterm exam")).lower()
    assert len(break_down("Something unusual")) >= 3
