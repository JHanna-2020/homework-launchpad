from datetime import date, datetime

import pytest

from app.importer import MAX_LINES, parse_lines

MON = date(2026, 12, 14)  # a Monday


def one(line, today=MON):
    (p,) = parse_lines(line, today)
    return p


@pytest.mark.parametrize(
    "line,title,due",
    [
        ("Lab 3 due Fri 11:59pm", "Lab 3", datetime(2026, 12, 18, 23, 59)),
        ("12/18 Problem set 4", "Problem set 4", datetime(2026, 12, 18, 23, 59)),
        ("Midterm - Dec 9", "Midterm", datetime(2026, 12, 9, 23, 59)),
        ("- HW 5: Sept 3rd", "HW 5", datetime(2027, 9, 3, 23, 59)),
        ("1. Quiz tomorrow at 5pm", "Quiz", datetime(2026, 12, 15, 17, 0)),
        ("Final project due next mon", "Final project", datetime(2026, 12, 21, 23, 59)),
        ("ECEN 3300 lab, due 3/2/27 at 9am", "ECEN 3300 lab", datetime(2027, 3, 2, 9, 0)),
        ("Due Jan 15 - Project proposal", "Project proposal", datetime(2027, 1, 15, 23, 59)),
        ("Essay due 31 January", "Essay", datetime(2027, 1, 31, 23, 59)),
        ("Read chapter 4", "Read chapter 4", None),
    ],
)
def test_lines(line, title, due):
    p = one(line)
    assert (p.title, p.due) == (title, due)


def test_weekday_today_is_today_but_next_weekday_is_a_week_out():
    assert one("Quiz mon").due.date() == MON
    assert one("Quiz next mon").due.date() == date(2026, 12, 21)


def test_blank_lines_bullets_and_limits():
    text = "\n\n* One\n- Two Dec 20\n   \n3) Three\n"
    assert [p.title for p in parse_lines(text, MON)] == ["One", "Two", "Three"]
    assert len(parse_lines("\n".join(f"Task {i}" for i in range(100)), MON)) == MAX_LINES
    assert parse_lines("12/18\n-\n", MON) == []  # a date alone is not an assignment


def test_impossible_dates_are_left_in_the_title():
    assert one("Lab 2/30 redo").due is None


def test_import_endpoint_creates_assignments_with_steps_and_local_deadlines(client, headers):
    text = "Verilog lab 3 due Dec 18 11pm\nData structures problem set\n"
    r = client.post("/assignments/import?tz_offset=-360", json={"text": text}, headers=headers)  # UTC-6
    assert r.status_code == 201
    first, second = r.json()
    assert first["title"] == "Verilog lab 3" and len(first["steps"]) > 3
    # 11 pm on Dec 18 at UTC-6 is 05:00 UTC on Dec 19 (whatever year "Dec 18" resolves to today)
    due = datetime.fromisoformat(first["due_at"].replace("Z", "+00:00"))
    assert (due.month, due.day, due.hour, due.minute) == (12, 19, 5, 0)
    assert second["due_at"] is None and len(second["steps"]) > 0
    assert len(client.get("/assignments", headers=headers).json()) == 2


def test_import_rejects_empty_and_needs_login(client, headers):
    assert client.post("/assignments/import", json={"text": "  \n - \n"}, headers=headers).status_code == 422
    assert client.post("/assignments/import", json={"text": ""}, headers=headers).status_code == 422
    assert client.post("/assignments/import", json={"text": "x"}).status_code == 401


def test_weekday_words_inside_titles_are_not_dates():
    from datetime import date
    from app.importer import parse_lines

    out = parse_lines("Monte Carlo lab\nWedding speech draft", date(2026, 12, 14))
    assert [p.title for p in out] == ["Monte Carlo lab", "Wedding speech draft"]
    assert all(p.due is None for p in out)


def test_weekday_next_to_date_is_removed_from_title():
    from datetime import date
    from app.importer import parse_lines

    (p,) = parse_lines("Fri 12/18 Pset", date(2026, 12, 14))
    assert p.title == "Pset"


def test_too_many_lines_is_rejected(client, headers):
    r = client.post("/assignments/import", json={"text": "\n".join(f"Task {i}" for i in range(41))}, headers=headers)
    assert r.status_code == 422
