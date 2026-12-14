"""URL routes. API views are added in Phase 2 (routing/urls.py)."""

from django.http import JsonResponse
from django.urls import path


def health(_request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("api/health", health),
]
