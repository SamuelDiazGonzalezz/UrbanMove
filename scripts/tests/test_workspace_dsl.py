"""Pruebas automáticas sobre el modelo Structurizr DSL, el pipeline CI y los docs añadidos."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DSL_PATH = ROOT / "docs" / "01-arquitectura" / "workspace.dsl"
CI_PATH = ROOT / ".github" / "workflows" / "ci.yml"
JUSTIFICACION_PATH = ROOT / "docs" / "03-operacion" / "JUSTIFICACION-INFRAESTRUCTURA.md"

EXPECTED_SERVICES = [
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
]

EXPECTED_LAMBDAS = [
    "analytics-ingest",
    "mart-builder",
    "reservation-expiration",
    "maintenance-detection",
    "demand-relocation",
]

SECRET_PATTERNS = [
    r"AKIA[0-9A-Z]{16}",
    r"BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY",
    r"ghp_[A-Za-z0-9]{36}",
]


class WorkspaceDslAndCiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.assertTrue(DSL_PATH.is_file(), f"No existe {DSL_PATH}")
        self.dsl = DSL_PATH.read_text(encoding="utf-8")

    def test_dsl_has_balanced_braces(self) -> None:
        balance = 0
        for ch in self.dsl:
            if ch == "{":
                balance += 1
            elif ch == "}":
                balance -= 1
            self.assertGreaterEqual(balance, 0, "Llave de cierre '}' inesperada en workspace.dsl")
        self.assertEqual(balance, 0, "Llaves '{' / '}' desbalanceadas en workspace.dsl")

    def test_dsl_contains_all_13_microservices(self) -> None:
        for service in EXPECTED_SERVICES:
            self.assertIn(f'"{service}"', self.dsl, f"Falta el microservicio {service} en workspace.dsl")

    def test_dsl_contains_all_5_lambdas(self) -> None:
        for fn in EXPECTED_LAMBDAS:
            self.assertIn(f'"{fn}"', self.dsl, f"Falta la Lambda {fn} en workspace.dsl")

    def test_dsl_contains_required_c4_views(self) -> None:
        for keyword in ("systemContext", "container ", "deployment ", "component reservations", "component rides", "!components", "styles"):
            self.assertIn(keyword, self.dsl, f"Falta la sección '{keyword}' en workspace.dsl")

    def test_ci_workflow_runs_on_pr_and_includes_structurizr(self) -> None:
        ci = CI_PATH.read_text(encoding="utf-8")
        self.assertIn("pull_request:", ci)
        self.assertIn("structurizr:", ci)
        self.assertIn("structurizr/structurizr", ci)
        self.assertIn("upload-artifact", ci)

    def test_docs_contain_no_obvious_secrets(self) -> None:
        content = JUSTIFICACION_PATH.read_text(encoding="utf-8")
        for pattern in SECRET_PATTERNS:
            self.assertIsNone(re.search(pattern, content), f"Posible secreto detectado: {pattern}")


if __name__ == "__main__":
    unittest.main()
