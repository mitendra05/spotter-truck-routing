"""Gunicorn settings, read automatically from the working directory (docs/06-DEPLOYMENT.md).

One worker on purpose: plans live in Django's in-process cache, and /api/heatmap must reach the
same process that served /api/plan (D-24). Threads cover concurrency, since requests mostly
wait on ORS and Open-Meteo.
"""

import os

_secret = os.getenv("DJANGO_SECRET_KEY", "").strip()
if len(_secret) < 32 or _secret == "change-me":
    raise SystemExit("DJANGO_SECRET_KEY must be set to a random value of 32+ characters.")

bind = f"0.0.0.0:{os.getenv('PORT', '8000')}"
workers = 1
worker_class = "gthread"
threads = int(os.getenv("GUNICORN_THREADS", "8"))
timeout = 60
accesslog = "-"
errorlog = "-"
