"""Pruebas estáticas de segmentación de redes y endurecimiento en docker-compose.yml."""

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

MICROSERVICES = {
    "identity",
    "user-profiles",
    "zones",
    "inventory",
    "availability",
    "telemetry",
    "reservations",
    "rides",
    "incidents",
    "maintenance",
    "relocation",
    "history",
    "analytics",
}

EXPECTED_NETWORKS = {"edge-net", "proxy-net", "app-net", "data-net", "lambda-net"}
INTERNAL_NETWORKS = {"proxy-net", "app-net", "data-net", "lambda-net"}
LAMBDA_TARGET_SERVICES = {"reservations", "maintenance"}


class DockerNetworkSegmentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        result = subprocess.run(
            ["docker", "compose", "--profile", "load", "config", "--format", "json"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise AssertionError(f"docker compose config falló:\n{result.stderr}")
        cls.config = json.loads(result.stdout)
        cls.services = cls.config["services"]
        cls.networks = cls.config["networks"]

    def _service_nets(self, name: str) -> set[str]:
        return set(self.services[name].get("networks", {}).keys())

    def test_expected_networks_exist_and_private_ones_are_internal(self) -> None:
        self.assertTrue(
            EXPECTED_NETWORKS.issubset(self.networks.keys()),
            f"Faltan redes esperadas. Encontradas: {sorted(self.networks.keys())}",
        )
        for net_name in INTERNAL_NETWORKS:
            self.assertTrue(
                self.networks[net_name].get("internal", False),
                f"La red '{net_name}' debe declarar internal: true",
            )
        self.assertFalse(
            self.networks["edge-net"].get("internal", False),
            "edge-net debe permanecer externa para el punto de entrada HTTP",
        )

    def test_gateway_is_isolated_from_data_app_and_lambda_networks(self) -> None:
        self.assertEqual(self._service_nets("gateway"), {"edge-net", "proxy-net"})

    def test_locust_only_accesses_edge_network(self) -> None:
        self.assertEqual(self._service_nets("locust"), {"edge-net"})

    def test_postgres_is_isolated_from_edge_proxy_and_app_networks(self) -> None:
        self.assertEqual(self._service_nets("postgres"), {"data-net", "lambda-net"})

    def test_terraform_only_accesses_edge_and_app_networks(self) -> None:
        self.assertEqual(self._service_nets("terraform"), {"edge-net", "app-net"})

    def test_keycloak_bridges_only_app_and_data_networks(self) -> None:
        self.assertEqual(self._service_nets("keycloak"), {"app-net", "data-net"})

    def test_microservices_follow_least_privilege_network_matrix(self) -> None:
        for svc in MICROSERVICES:
            expected = {"proxy-net", "app-net", "data-net"}
            if svc in LAMBDA_TARGET_SERVICES:
                expected.add("lambda-net")
            self.assertEqual(
                self._service_nets(svc),
                expected,
                f"Redes inesperadas para microservicio '{svc}'",
            )

    def test_localstack_lambda_docker_network_matches_lambda_net(self) -> None:
        expected_name = self.networks["lambda-net"]["name"]
        env = self.services["localstack"].get("environment", {})
        self.assertEqual(env.get("LAMBDA_DOCKER_NETWORK"), expected_name)
        self.assertEqual(self._service_nets("localstack"), {"app-net", "lambda-net"})

    def test_sensitive_ports_are_bound_to_loopback(self) -> None:
        for svc in ("postgres", "localstack", "keycloak"):
            ports = self.services[svc].get("ports", [])
            self.assertTrue(ports, f"{svc} debe declarar puertos locales para dev")
            for port in ports:
                self.assertEqual(
                    port.get("host_ip"),
                    "127.0.0.1",
                    f"El puerto {port.get('published')} de '{svc}' debe estar ligado a 127.0.0.1",
                )


if __name__ == "__main__":
    unittest.main()
