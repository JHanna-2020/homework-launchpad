# Deploy it for free (about 15 minutes)

The repo ships as **one** web service: the API also serves the built website, so you only need
two free accounts. Free-tier limits and signup requirements (including whether a card is asked for) change, so check each pricing page.

| Part | Where | Notes |
|---|---|---|
| Website + API | Render free web service | Sleeps after ~15 idle minutes; the first visit afterwards takes about a minute to wake. |
| Database | Neon or Supabase free Postgres | Don't use Render's free Postgres: it expires after 30 days. |

## Steps

1. **Database.** Create a free project at [neon.tech](https://neon.tech) (or Supabase) and copy its connection string.
   The string it gives you starts with `postgresql://`. **Replace that with `postgresql+psycopg://`** and make sure it ends with `?sslmode=require`, e.g. `postgresql+psycopg://USER:PASSWORD@HOST/DB?sslmode=require`.
2. **Render.** You only need one **Web Service** (Free instance type); no Render Postgres, Static Site, or Cron Job. New → **Blueprint** → pick this repo. Render reads `render.yaml` and builds the `Dockerfile`.
3. When asked, paste the connection string as `DATABASE_URL`. `SECRET_KEY` is generated for you.
4. Open the URL Render gives you. Sign up, add an assignment, done.
5. Put the live URL at the top of the README and on your resume.

Migrations run automatically on every start (`alembic upgrade head`).

## Keeping it awake (optional)

The free service sleeps when nobody visits. For an interview, open it a minute beforehand.
A free uptime pinger hitting `/health` every 10 minutes also keeps it warm.

## Without Docker

Frontend on Vercel/Cloudflare Pages (`VITE_API_URL` = your API URL) and the backend on any Python host with
`CORS_ORIGINS` set to the frontend URL. The single-service setup above is simpler.
