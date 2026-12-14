# 06 · Deployment

## Backend: Railway

- Root directory: `backend/`. Railway's Railpack builder detects Django (`manage.py`), installs `requirements.txt`, and starts `python manage.py migrate && gunicorn config.wsgi:application`. No Railway config file is used: Railway's config-as-code is deprecated.
- `backend/gunicorn.conf.py` (read by gunicorn from the working directory) binds `0.0.0.0:$PORT` and runs **1 worker × 8 threads** (`gthread`, timeout 60 s). One worker on purpose, because plans live in the in-process cache that `/api/heatmap` reads (D-24). It refuses to start without a random `DJANGO_SECRET_KEY` of 32+ characters.
- Python 3.12 pinned in `backend/.python-version`.
- `RAILWAY_PUBLIC_DOMAIN` (set by Railway) and `healthcheck.railway.app` are added to `ALLOWED_HOSTS` automatically.
- Static: WhiteNoise (the API serves no static files; the JSON renderer only).

| Env var | Value |
|---|---|
| `ORS_API_KEY` | from the HeiGIT account dashboard (account.heigit.org) |
| `DJANGO_SECRET_KEY` | random, 32+ characters: `python3 -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `CORS_ALLOWED_ORIGINS` | the Vercel URL, e.g. `https://spotter-truck-routing.vercel.app` (no trailing slash) |
| `DJANGO_DEBUG` | optional; defaults to `false` (D-25) |
| `DJANGO_ALLOWED_HOSTS` | optional; extra hosts beyond the Railway domain |
| `ORS_BASE_URL` | optional, defaults to `https://api.heigit.org` |

No database is needed (plans live in cache). The default SQLite stays only for Django internals.

### Steps (dashboard)

1. Railway → New Project → Deploy from GitHub repo → `spotter-truck-routing`.
2. Service → Settings → Source → **Root Directory** `backend`.
3. Service → Variables: `ORS_API_KEY`, `DJANGO_SECRET_KEY` (and `CORS_ALLOWED_ORIGINS` once Vercel has a URL).
4. Service → Settings → Networking → **Generate Domain**. Optional: Deploy → Healthcheck Path `/api/health`.
5. Check `https://<railway-domain>/api/health` returns `{"status": "ok"}`.
6. Redeploys: the live service is linked as an **Upstream Repo** (Railway's GitHub app cannot read the repo, so "Auto deploy unavailable"). After pushing to `main`, open Settings → Source → **Check for updates → Update**. To get automatic deploys, give Railway's GitHub app access to `spotter-truck-routing` (GitHub → Settings → Applications → Railway → Repository access).

Live: backend `https://spotter-truck-routing-production.up.railway.app`, frontend `https://spotter-truck-routing-pink.vercel.app` (`spotter-truck-routing.vercel.app` belongs to another account).

## Frontend: Vercel

- Root: `frontend/`. Framework preset Vite. Build: `npm run build`. Output: `dist/`.
- Env: `VITE_API_BASE_URL=https://<railway-domain>/api` (build-time; redeploy after changing it). Without it the app calls `/api` on its own origin, which only works through the Vite dev proxy.

### Steps (dashboard)

1. Vercel → Add New → Project → import `spotter-truck-routing`.
2. **Root Directory** `frontend`; preset Vite (auto-detected).
3. Environment Variables: `VITE_API_BASE_URL` = `https://<railway-domain>/api`.
4. Deploy, then put the Vercel URL into Railway's `CORS_ALLOWED_ORIGINS` (Railway redeploys on variable change).

## Smoke test after deploy

1. `GET /api/health` → 200
2. Chicago → Denver, 42,000 lb, 25 mi → 3 routes, banner, heatmap loads, slider smooth
3. Chicago → Joliet (< 95 km path) → 3 routes via native alternatives
4. Departure in the past → clear error toast
5. Hard refresh on a phone → page usable

## Git

- Public GitHub repo `spotter-truck-routing`.
- Note: git in the Desktop folder needs **delete permission** for Claude (git removes its own lock files). Either grant it or run `git` yourself in Terminal.
