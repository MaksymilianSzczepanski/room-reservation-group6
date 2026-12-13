"""Register a healthy container in Consul for peer lookup and gateway routing.

Every container registers under its own ID and IP address, so running several
replicas of one service (``docker compose up -d --scale rooms=2``) shows them as
separate instances that the gateway balances between. A replica that stops
passing its health check is removed from the catalog after one minute.
"""
import json
import os
import socket
import time
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from microservices.settings import SERVICE_NAME

catalog = os.environ.get("CONSUL_HTTP_ADDR", "http://consul:8500")
address = os.environ.get("SERVICE_ADDRESS") or socket.gethostbyname(socket.gethostname())
instance_id = f"{SERVICE_NAME}-{socket.gethostname()}"
definition = {
    "ID": instance_id,
    "Name": SERVICE_NAME,
    "Address": address,
    "Port": 8000,
    "Meta": {"container": socket.gethostname()},
    "Tags": [
        "traefik.enable=true",
        f"traefik.http.routers.{SERVICE_NAME}.rule=PathPrefix(`/api/{SERVICE_NAME}/`)",
        f"traefik.http.routers.{SERVICE_NAME}.entrypoints=web",
        f"traefik.http.services.{SERVICE_NAME}.loadbalancer.server.port=8000",
    ],
    "Check": {
        # Service-specific path: if this IP is later reused by another service,
        # the check fails (404) instead of keeping a stale entry "passing".
        "HTTP": f"http://{address}:8000/api/{SERVICE_NAME}/health/", "Interval": "5s", "Timeout": "2s",
        "DeregisterCriticalServiceAfter": "1m",
    },
}


def put(path, body=None):
    request = Request(catalog + path, data=None if body is None else json.dumps(body).encode(), method="PUT",
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=3):
        pass


def stale_ids():
    """Entries left by earlier containers: the old ID == name scheme, or another entry with this IP.

    Docker reuses IP addresses after containers are recreated, so any other registration
    claiming this container's address is out of date.
    """
    with urlopen(catalog + "/v1/agent/services", timeout=3) as result:
        services = json.load(result)
    return [sid for sid, item in services.items()
            if sid != instance_id and (sid == SERVICE_NAME or item.get("Address") == address)]


for attempt in range(30):
    try:
        try:
            for sid in stale_ids():
                put(f"/v1/agent/service/deregister/{quote(sid)}")
        except (URLError, ValueError):
            pass
        put("/v1/agent/service/register", definition)
        break
    except OSError:
        if attempt == 29:
            raise
        time.sleep(2)
