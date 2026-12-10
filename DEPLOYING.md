# Deployment notes (BCL ARENA)

This project is a FastAPI + PostgreSQL app with WebSockets (live score) and image uploads.
- **Frontend**: static files in `frontend/` (deploy on Vercel)
- **Backend**: FastAPI in `backend/` (deploy on Render)

## Recommended setup (what to use)

- **Frontend:** Vercel
- **Backend:** Render Web Service (Python)
- **Database:** Neon or Supabase PostgreSQL (free tier)  *(recommended)*
  - You can also use Render PostgreSQL, but free/expiry limits may apply depending on plan.
- **Image storage (logos/photos):** Cloudinary (free tier)

This gives you one public Vercel link for everyone, while Render hosts the API/DB-connected backend.

## 1) Create hosted PostgreSQL (Neon or Supabase)

Create a Postgres DB and copy the connection string.

### Supabase (important for Render)
Use the **Pooler connection string** (IPv4), not the Direct connection.
- Supabase Dashboard -> your project -> **Connect** (top bar)
- Under connection string, choose **Session pooler** (recommended) or **Transaction pooler**
- Copy the **URI** and replace `[YOUR-PASSWORD]`
- It should look like:
  - `postgresql://postgres.<project-ref>:[YOUR-PASSWORD]@aws-0-<region>.pooler.supabase.com:5432/postgres` (session pooler)
  - or port `6543` for transaction pooler

If you use Supabase **Direct connection** (`db.<ref>.supabase.co`), Render may fail with:
`Network is unreachable` (IPv6). That means the DB host is resolving to IPv6 and Render can't reach it.

### URL format
Use a SQLAlchemy/psycopg-compatible URL format (recommended):
- `postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME?sslmode=require`

Notes:
- If your provider gives `postgres://...` or `postgresql://...`, the backend now auto-normalizes it.
- Keep `sslmode=require` for Supabase/cloud Postgres.
- Do **not** use `localhost` / `127.0.0.1` on Render.

## 2) Deploy backend on Render

### Option A: Blueprint (easy)
This repo includes `render.yaml`.
1. Push this repo to GitHub.
2. In Render: **New +** -> **Blueprint** -> select your repo.
3. Render will detect `render.yaml`.

### Option B: Manual Web Service
- Root Directory: `backend`
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`

### Backend environment variables (Render)
Set these in Render:
- `DATABASE_URL` = your hosted Postgres URL (Neon/Supabase)
- `SECRET_KEY` = long random secret
- `ADMIN_EMAIL` = `technical123@gmail.com`
- `ADMIN_PASSWORD` = a strong password you choose
- `ADMIN_NAME` = `BCL Admin` (optional)
- `CORS_ORIGINS` = your Vercel URL(s), comma-separated
  - Example: `https://your-project.vercel.app,http://localhost:8000`
- `CORS_ORIGIN_REGEX` = `https://.*\.vercel\.app` (optional, helps preview deployments)

### Cloudinary (free image store/fetch)
Set these on Render so team logos/player photos persist:
- `CLOUDINARY_CLOUD_NAME`
- `CLOUDINARY_API_KEY`
- `CLOUDINARY_API_SECRET`
- `CLOUDINARY_FOLDER` = `bcl-arena` (optional)

(Or use `CLOUDINARY_URL` instead of the 3 separate vars.)

### After deploy
- Backend health check: `https://<your-render-backend>.onrender.com/api/health`
- The backend auto-creates tables on startup and auto-creates/updates the admin user from env vars.

## 3) Deploy frontend on Vercel

1. In Vercel, import the same GitHub repo.
2. Set **Root Directory** to `frontend`.
3. Before deploy, edit `frontend/js/config.js` and set:
   - `API_BASE: "https://<your-render-backend>.onrender.com"`
4. Deploy.

Your public link will be the Vercel URL (share this link).

## 4) Final checks (important)

- Open Vercel site -> admin login works with the configured `ADMIN_EMAIL` and `ADMIN_PASSWORD`
- Create team + upload logo (logo should load after refresh/redeploy if Cloudinary is configured)
- Score a match and confirm public match page updates live
- Confirm leaderboard updates after match completion

## Notes / common issues

- **Login shows "Request failed" on Vercel**: `API_BASE` is empty or wrong, or backend CORS is missing your Vercel domain.
- **Images disappear after redeploy**: Cloudinary env vars not set on Render (local uploads are ephemeral on cloud hosts).
- **Backend fails on startup**: `DATABASE_URL` is wrong or still pointing to localhost.
- **Render free service sleeps**: first request may take 30-60s to wake up.

## Local development

- Local backend uses SQLite by default (`backend/.env`)
- Run locally: `uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend`
