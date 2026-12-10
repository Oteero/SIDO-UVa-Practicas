import socket
import sys
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from servicios import db, storage, vision


@pytest.fixture(autouse=True)
def aislar_entorno(monkeypatch, tmp_path):
    monkeypatch.setenv("MODO_SIMULADO", "1")
    monkeypatch.setattr(db, "RUTA_SQLITE_LOCAL", tmp_path / "test_quejas.db")
    monkeypatch.setattr(storage, "CARPETA", tmp_path / "uploads_simulado")
    monkeypatch.setattr(vision, "MUESTRAS", tmp_path / "ocr_simulado")

    def sin_red(*_args, **_kwargs):
        raise RuntimeError("No debe haber conexiones de red reales durante los tests unitarios.")

    monkeypatch.setattr(socket.socket, "connect", sin_red)
    monkeypatch.setattr(socket.socket, "connect_ex", sin_red)
