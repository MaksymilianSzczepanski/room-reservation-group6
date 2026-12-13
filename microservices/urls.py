from django.http import JsonResponse
from django.urls import include, path
from .settings import SERVICE_NAME


def health(_request):
    return JsonResponse({"service": SERVICE_NAME, "status": "ok"})


urlpatterns = [
    path("health/", health),
    # Service-specific health path used by Consul: another service that later
    # reuses this container's IP answers 404 here, so a stale entry turns critical.
    path(f"api/{SERVICE_NAME}/health/", health),
    path(f"api/{SERVICE_NAME}/", include(f"microservices.{SERVICE_NAME}.urls")),
]
