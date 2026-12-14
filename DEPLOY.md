# Deploy it for free (about 15 minutes)

The repo ships as **one** web service: the API also serves the built website, so you only need
two free accounts. Free-tier limits and signup requirements (including whether a card is asked for) change, so check each pricing page.

| Part | Where | Notes |
|---|---|---|
| Website + API | Render free web service | Sleeps after ~15 idle minutes; the first visit afterwards takes about a minute to wake. |
| Database | Supabase (or Neon) free Postgres | Don't use Render's free Postgres: it expires after 30 days. A free Supabase project is paused after about a week with no activity; open the dashboard and press **Restore** if that happens. |

## Steps

1. **Database (Supabase).** In your Supabase project press **Connect** at the top and choose the **Session pooler** connection string (port `5432`, host like `aws-0-REGION.pooler.supabase.com`, user like `postgres.PROJECTREF`).
   - Use the **Session pooler**, not "Direct connection": the direct host is IPv6-only on the free plan and Render's free instances can't reach it. Don't use the Transaction pooler (port `6543`) either.
   - Replace `[YOUR-PASSWORD]` with your database password. If it has characters like `@ : / ? # %`, change the password to letters and numbers or URL-encode it.
   - Paste it as is. The app accepts `postgres://` and `postgresql://` and switches to its driver (`postgresql+psycopg://`) by itself. The full string looks like
     `postgresql://postgres.PROJECTREF:PASSWORD@aws-0-REGION.pooler.supabase.com:5432/postgres`.
   - Neon works the same way: paste its connection string (it already ends in `?sslmode=require`).
2. **Render.** You only need one **Web Service** (Free instance type); no Render Postgres, Static Site, or Cron Job. New → **Blueprint** → pick this repo. Render reads `render.yaml` and builds the `Dockerfile`.
3. When asked, paste the connection string as `DATABASE_URL` (a secret; don't commit it). `SECRET_KEY` is generated for you.
4. Open the URL Render gives you. Sign up, add an assignment, done.
5. Put the live URL at the top of the README and on your resume.

Migrations run automatically on every start (`alembic upgrade head`).

## Sign in with Google (optional)

The login page shows a "Continue with Google" button once the server knows a Google client ID. Email and password login keeps working. Google-verified emails are matched to an existing account with the same email, or a new account is created. This uses Google's sign-in button, so you only need a **client ID** (it is public). There is **no client secret** and **no redirect URI** to set up. It costs nothing.

1. Go to the [Google Cloud console](https://console.cloud.google.com) and create a project (any name, for example `homework-launchpad`).
2. Open **APIs & Services → OAuth consent screen** (newer consoles call it **Google Auth Platform**) and press **Get started**. App name: `Homework Launchpad`; user support email and developer contact: yours; Audience: **External**. Under **Authorized domains** add `onrender.com` only if the console asks for one.
3. Under **Audience**, press **Publish app** (status "In production"). Basic sign-in (email and profile) needs no Google review. If you leave it in "Testing", only the test users you list can sign in.
4. Open **Clients** (or **Credentials → Create credentials → OAuth client ID**), choose **Web application**, and fill in:
   - **Authorized JavaScript origins**: `https://homework-launchpad.onrender.com` (use your real Render URL, no trailing slash), and for trying it locally `http://localhost:5173` and `http://localhost`.
   - **Authorized redirect URIs**: leave empty.
5. Press **Create** and copy the **Client ID** (it ends in `.apps.googleusercontent.com`).
6. In Render, open your service → **Environment** → add `GOOGLE_CLIENT_ID` = that client ID → **Save**. Render redeploys. Open the site; the Google button appears above the email form.

Changes to origins can take a few minutes to start working. If the button shows but Google says `origin_mismatch` or "Error 400", the URL in your browser isn't in the Authorized JavaScript origins list exactly (check `https`, no trailing slash, and the port when local).
To run it locally, put `GOOGLE_CLIENT_ID` in the environment of the backend before starting it; without it the button simply doesn't appear.

## Keeping it awake (optional)

The free service sleeps when nobody visits. For an interview, open it a minute beforehand.
A free uptime pinger hitting `/health` every 10 minutes also keeps it warm.

## Without Docker

Frontend on Vercel/Cloudflare Pages (`VITE_API_URL` = your API URL) and the backend on any Python host with
`CORS_ORIGINS` set to the frontend URL. The single-service setup above is simpler.

## If it doesn't start

Open the service's **Logs** on Render.
- `could not translate host name` or `Network is unreachable`: you used the Direct connection. Switch to the Session pooler string.
- `password authentication failed` or `Tenant or user not found`: the user must be `postgres.PROJECTREF` (with the dot) for the pooler, and the password the database password you set, not your Supabase login.
- `prepared statement ... does not exist`: you used the Transaction pooler (port 6543). Use the Session pooler (5432).
