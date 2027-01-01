"""Pruebas de carga con Locust para UrbanMove (urbanmove.pdf §7.2 y §15).

Ejecución local (UI en http://localhost:8089):
    uv run --group load locust -f scripts/load/locustfile.py --host http://localhost:8080

O con Docker Compose:
    docker compose --profile load up -d locust
"""

import random

from locust import HttpUser, between, task

ZONES = ["vegueta", "triana", "ciudad-jardin", "mesa-y-lopez", "las-canteras", "santa-catalina", "la-isleta"]


def login(client, username: str, password: str = "urbanmove") -> str | None:
    resp = client.post("/api/auth/login", json={"username": username, "password": password}, name="/api/auth/login")
    if resp.status_code == 200:
        return resp.json().get("accessToken")
    return None


class RiderUser(HttpUser):
    weight = 4
    wait_time = between(1, 3)

    def on_start(self) -> None:
        self.token = login(self.client, random.choice(["ana", "luis"]))
        self.headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}

    @task(3)
    def browse_availability(self) -> None:
        zone = random.choice(ZONES)
        self.client.get(f"/api/availability?zoneId={zone}", headers=self.headers, name="/api/availability?zoneId=*")

    @task(1)
    def reserve_and_cancel(self) -> None:
        if not self.token:
            return
        zone = random.choice(ZONES)
        resp = self.client.get(f"/api/availability?zoneId={zone}", headers=self.headers, name="/api/availability?zoneId=*")
        if resp.status_code != 200:
            return
        available = [v for v in resp.json() if v.get("state") == "AVAILABLE"]
        if not available:
            return
        vehicle = random.choice(available)
        res = self.client.post(
            "/api/reservations",
            json={"vehicleId": vehicle["vehicleId"]},
            headers=self.headers,
            name="/api/reservations [POST]",
        )
        if res.status_code == 201:
            rid = res.json().get("reservationId")
            if rid:
                self.client.post(f"/api/reservations/{rid}/cancel", headers=self.headers, name="/api/reservations/*/cancel")


class OpsUser(HttpUser):
    weight = 1
    wait_time = between(2, 5)

    def on_start(self) -> None:
        self.token = login(self.client, "gerencia")
        self.headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}

    @task(2)
    def view_dashboard(self) -> None:
        if not self.token:
            return
        self.client.get("/api/analytics/dashboard", headers=self.headers, name="/api/analytics/dashboard")

    @task(1)
    def view_history(self) -> None:
        if not self.token:
            return
        self.client.get("/api/history", headers=self.headers, name="/api/history")
