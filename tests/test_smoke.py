"""Garante que o pacote importa."""

import lab


def test_package_imports() -> None:
    assert lab.__version__ == "0.1.0"
