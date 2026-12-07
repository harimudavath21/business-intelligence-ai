# Deployment Guide — business-intelligence-ai prediction platform

This repository includes production configurations for **PostgreSQL**, **FastAPI**, and **Streamlit** using Docker (`Dockerfile.api`, `Dockerfile.streamlit`, `docker-compose.yml`) and Render (`render.yaml`).

---

## Option 1: One-Click Cloud Deployment on Render (Recommended)

Render natively hosts PostgreSQL, FastAPI, and Streamlit (with WebSocket support) in one Blueprint (`render.yaml`).

1. **Push your repository to GitHub:**
   ```powershell
   git add -A
   git commit -m "Deploy business-intelligence-ai prediction platform"
   git push origin main
   ```
   > Ensure `.env`, `.venv/`, and `database/*.db` are ignored by `.gitignore` (already configured).

2. **Deploy via Render Blueprint:**
   - Sign in at [https://dashboard.render.com](https://dashboard.render.com).
   - Click **New +** → **Blueprint** and connect your GitHub repository (`business-intelligence-ai`).
   - Render detects `render.yaml` and provisions:
     - `bi-ai-postgres` (Managed PostgreSQL database)
     - `bi-ai-api` (FastAPI backend on port `8000`)
     - `bi-ai-dashboard` (Streamlit frontend on port `8501`)

3. **Connect Frontend to Backend HTTPS URL:**
   - Once `bi-ai-api` finishes deploying, copy its public URL (e.g., `https://bi-ai-api.onrender.com`).
   - Open `bi-ai-dashboard` → **Environment** and set:
     ```text
     API_BASE_URL=https://bi-ai-api.onrender.com
     ```
   - Open `bi-ai-api` → **Environment** and set `ALLOWED_ORIGINS` to your dashboard URL (e.g., `https://bi-ai-dashboard.onrender.com`).
   - Trigger a manual redeploy on `bi-ai-dashboard` and open your live Streamlit URL.

---

## Option 2: Streamlit Community Cloud (UI) + Render / Railway (API + PostgreSQL)

1. Deploy `bi-ai-api` + PostgreSQL on **Render** or **Railway** using `Dockerfile.api`.
2. Go to [https://share.streamlit.io](https://share.streamlit.io) → **Create app**.
3. Select your GitHub repo, branch `main`, and main file path: `app/main.py` (or `main.py`).
4. In **Advanced settings → Secrets**, add:
   ```toml
   API_BASE_URL = "https://your-fastapi-backend-url"
   APP_NAME = "business-intelligence-ai prediction platform"
   ```
5. Click **Deploy**.

---

## Option 3: Self-Hosted Docker Compose (VPS / AWS / GCP / Azure VM)

```powershell
# Set required secrets in environment or .env
$env:POSTGRES_PASSWORD = "ChooseAStrongPostgresPassword"
$env:JWT_SECRET_KEY = "ReplaceWithLongRandomSecretKeyAtLeast32Chars"

docker compose up -d --build
```

- FastAPI & Swagger: `http://<server-ip>:8000/docs`
- Streamlit Dashboard: `http://<server-ip>:8501`

---

## Option 4: Vercel Container Runtime (Experimental Beta)

This repository includes `vercel.json` and `.vercelignore` configured for Vercel Container Services (`api` via `Dockerfile.api` and `ui` via `Dockerfile.streamlit`).

> **Important caveats:** Vercel Container Services and WebSocket routing for Streamlit are beta features. Because Vercel does not persist local SQLite files, you **must** configure an external managed PostgreSQL `DATABASE_URL` (e.g., Neon, Supabase, or RDS) before deploying. If Streamlit WebSocket sessions disconnect on Vercel, host Streamlit on **Render** (`render.yaml`) or **Streamlit Community Cloud** and keep the FastAPI backend on Vercel or Render.

1. Import `harimudavath21/business-intelligence-ai` in the [Vercel Dashboard](https://vercel.com/new) (or install Node.js and run `npm i -g vercel`, then `vercel --prod`).
2. Add these **Environment Variables** in Vercel Project Settings:
   - `APP_NAME` = `business-intelligence-ai prediction platform`
   - `DATABASE_URL` = `postgresql+psycopg2://<user>:<password>@<host>:5432/<db>`
   - `JWT_SECRET_KEY` = `<long-random-secret>`
   - `API_BASE_URL` = `https://<your-vercel-domain>/api`
   - `ALLOWED_ORIGINS` = `https://<your-vercel-domain>`
3. Redeploy and verify `/api/health`, `/api/ready`, and the Streamlit UI.

---

## Production Security Checklist

- Use a managed **PostgreSQL** `DATABASE_URL` (`postgresql+psycopg2://...`) in production rather than local SQLite.
- Set a strong random `JWT_SECRET_KEY` (32+ characters).
- Restrict `ALLOWED_ORIGINS` on FastAPI to your deployed Streamlit domain.
- Serve both services behind HTTPS/TLS (handled automatically by Render and Streamlit Community Cloud).
