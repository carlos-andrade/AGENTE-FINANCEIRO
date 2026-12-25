
from importlib.metadata import version

import agente_financeiro


def test_package_is_importable() -> None:
    assert agente_financeiro is not None


def test_package_version() -> None:
    assert version("agente-financeiro") == "0.1.0"
