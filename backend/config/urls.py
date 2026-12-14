"""URL routes. Every endpoint lives under /api (docs/04-API-SPEC.md)."""

from django.urls import include, path

urlpatterns = [
    path("api/", include("routing.urls")),
]
