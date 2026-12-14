# Homework Launchpad

A web app for students who put things off. Instead of a list of due dates, it turns each assignment into small steps, schedules them backward from the deadline, and tells you honestly whether you can still finish, based on how fast *you* actually work.

**Stack:** FastAPI (Python) · React + TypeScript · PostgreSQL · Alembic · Docker · GitHub Actions

![Dashboard](docs/screenshots/dashboard.png)

## What makes it different

- **Reality check.** Most trackers store a due date and stop there. Here every step has an estimate. When you finish a step you say how long it really took (or the focus timer records it). The ratio becomes your personal pace factor, and every open assignment gets a verdict: *On track*, *Tight*, *Won't fit*, or *Overdue*, plus the latest day you can comfortably start. It learns after three finished steps.

  ![Reality check](docs/screenshots/reality-check.png)

- **Small first steps, tuned for engineering coursework.** Templates for coding projects, hardware/circuit/FPGA labs, debugging, lab reports, problem sets, group projects and exam study (plus essays, reading and presentations). The type is auto-detected from the title ("Verilog lab 3", "OS project 2", "Discrete math pset 6") or picked by hand. Every breakdown starts with a step that takes a couple of minutes. No API key and no cost, because it's rule-based.

  ![Hardware lab breakdown](docs/screenshots/hardware-lab.png)
- **Backward planning.** Steps are spread from today so the last one lands the day before the due date. A "Today's plan" list collects what's due now across all classes.
- **One thing a day.** Each day you pick the single step you'll do. Finishing it counts as a win even if nothing else happens, and the app tracks how many daily promises you've kept.
- **Accountability partners.** Link up with a friend using an invite code. You see each other's streak, focus time and whether you did your one thing, and you can send a cheer. Partners never see assignments, courses, step text or notes (tested).
- **Just start.** A 10-minute timer tied to a step. Time worked is logged to the step and feeds your pace factor and your streak.

## Run it

```bash
docker compose up --build
```

- App: http://localhost:5173
- API docs: http://localhost:8000/docs

### Without Docker

```bash
# backend (SQLite by default)
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head   # also safe on a database from Step 1
uvicorn app.main:app --reload

# frontend
cd frontend && npm install && npm run dev
```

### Tests

```bash
cd backend && pytest
cd frontend && npm run build   # type-checks
```

CI runs both on every pull request.

## How the reality check works

`backend/app/reality.py`: personal factor = total actual minutes / total estimated minutes over finished steps (clamped to 0.5x-4x, needs 3+ samples). For each open assignment, remaining estimated minutes x factor is compared with the time available before the due date at a daily budget (90 min/day by default). That gives the verdict and a "start by" date. Every rule is covered by unit tests.

## Landing the PR stack

The pull requests are stacked: each one is based on the one before it, so they have to land in order. Merge them one at a time, oldest first:

| Order | PR | What it adds |
|---|---|---|
| 1 | #1 | Project foundation |
| 2 | #2 | Breakdown, planning, timer, streak, Reality check |
| 2b | #3 | Stuck rescue (another branch; land right after #2, see below) |
| 3 | #4 | Daily budget setting |
| 4 | #5 | One-service free deploy (Render + Neon) |
| 5 | #6 | Daily commitment ("one thing today") |
| 6 | #7 | Accountability partners |
| 7 | #8 | Redesign |
| 8 | #9 | Choose the name partners see |
| 9 | #10 | Weekly review |
| 10 | #11 | Download my data |

How to do each one on GitHub:
1. Merge the lowest open PR into `main`. Prefer **Create a merge commit**; squashing makes the next PR's diff look doubled.
2. GitHub retargets the next PR to `main` by itself only if the merged PR's branch is deleted on merge (tick **Delete branch**). If it doesn't, open it, press **Edit** by the title, and change the base branch to `main`.
3. Wait for the checks on that PR to go green, then merge it, and repeat.

Rough edges:
- **#3 (Stuck rescue) is from another branch** and edits some of the same files (`reality.py`, `main.py`). Land it after #2, expect a small merge conflict, and keep both sides' code.
- After every PR is in, run `pytest` in `backend/` and `npm run build` in `frontend/` once on `main`.
- Deploying is separate: follow `DEPLOY.md` once it's on `main`. It has not been tried against real Render and Neon accounts yet, so the first deploy is the real test.

## Notes on design choices

- Generic "if-then" planning prompts aren't included: [one study of 177 undergraduates](https://pmc.ncbi.nlm.nih.gov/articles/PMC5608091) found that SMART goals and implementation intentions didn't significantly reduce academic procrastination. Starting small and being honest about time are the bets this app makes instead.
- Streaks count a day if you either log focus time or finish a step, and an idle *today* doesn't break a streak that's still alive.

See [ROADMAP.md](ROADMAP.md) for what's next and [DEPLOY.md](DEPLOY.md) for free one-service hosting (Render + Neon).
