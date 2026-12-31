"""Helper para cargar cada Lambda por ruta (todas se llaman lambda_function.py)."""

import importlib.util
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock

LAMBDAS_DIR = Path(__file__).resolve().parents[1]


def load_lambda(name: str, monkeypatch=None, extra_env: dict[str, str] | None = None):
    if extra_env and monkeypatch is not None:
        for k, v in extra_env.items():
            monkeypatch.setenv(k, v)

    # Evitar fallos al importar pg8000 en CI si solo se testea lógica con mock.
    if "pg8000" not in sys.modules:
        pg = types.ModuleType("pg8000")
        native = types.ModuleType("pg8000.native")
        native.Connection = MagicMock()
        pg.native = native
        sys.modules["pg8000"] = pg
        sys.modules["pg8000.native"] = native

    # Garantizar que boto3.client no necesite credenciales reales al importar el módulo.
    boto3_mock = MagicMock()
    old_boto3 = sys.modules.get("boto3")
    sys.modules["boto3"] = boto3_mock
    try:
        path = LAMBDAS_DIR / name / "lambda_function.py"
        spec = importlib.util.spec_from_file_location(f"lambda_{name}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        if old_boto3 is None:
            sys.modules.pop("boto3", None)
        else:
            sys.modules["boto3"] = old_boto3
