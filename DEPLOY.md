# Deploying for free

Everything below has a free tier that needs no paid plan. Limits change, so check each
provider's pricing page before relying on them.

| Part | Where | Notes |
|---|---|---|
| Frontend | Vercel or Cloudflare Pages | Static build of `frontend/`. Set `VITE_API_URL` to your API URL. |
| Backend | Render free web service | Sleeps after ~15 idle minutes; the first request afterwards takes about a minute. |
| Database | Neon or Supabase free Postgres | Avoid Render's free Postgres: it expires after 30 days. |

## Backend (Render)

- Root directory: `backend`
- Build command: `pip install -r requirements.txt`
- Start command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Environment variables:
  - `DATABASE_URL`: your Postgres URL, written as `postgresql+psycopg://USER:PASSWORD@HOST/DB`
  - `SECRET_KEY`: a long random string (`python -c "import secrets; print(secrets.token_urlsafe(48))"`)
  - `CORS_ORIGINS`: your frontend URL, e.g. `https://your-app.vercel.app`

## Frontend (Vercel)

- Root directory: `frontend`, framework preset: Vite
- Environment variable: `VITE_API_URL` = your Render URL

Once it's live, put the URL at the top of the README.
