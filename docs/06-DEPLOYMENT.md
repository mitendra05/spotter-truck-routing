# 06 · Deployment

## Backend: Railway

- Root: `backend/`. Start: `gunicorn config.wsgi --workers 2 --threads 4 --timeout 60`.
- Static: WhiteNoise (admin only; the API needs no static files).
- Python 3.12 pinned in `runtime.txt` / `.python-version`.

| Env var | Example |
|---|---|
| `ORS_API_KEY` | from the HeiGIT account dashboard (account.heigit.org) |
| `ORS_BASE_URL` | optional, defaults to `https://api.heigit.org` |
| `DJANGO_SECRET_KEY` | random 50 chars |
| `DJANGO_DEBUG` | `false` |
| `DJANGO_ALLOWED_HOSTS` | `spotter-api.up.railway.app` |
| `CORS_ALLOWED_ORIGINS` | `https://spotter-truck-routing.vercel.app` |

No database is needed (plans live in cache). The default SQLite stays only for Django internals.

## Frontend: Vercel

- Root: `frontend/`. Build: `npm run build`. Output: `dist/`.
- Env: `VITE_API_BASE_URL=https://spotter-api.up.railway.app/api`.

## Smoke test after deploy

1. `GET /api/health` → 200
2. Chicago → Denver, 42,000 lb, 25 mi → 3 routes, banner, heatmap loads, slider smooth
3. Chicago → Joliet (< 95 km path) → 3 routes via native alternatives
4. Departure in the past → clear error toast
5. Hard refresh on a phone → page usable

## Git

- Public GitHub repo `spotter-truck-routing`.
- Note: git in the Desktop folder needs **delete permission** for Claude (git removes its own lock files). Either grant it or run `git` yourself in Terminal.
