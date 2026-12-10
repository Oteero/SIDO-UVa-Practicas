from datetime import datetime, timezone
import json
from unittest.mock import MagicMock

import pytest
from azure.core.exceptions import HttpResponseError, ResourceNotFoundError

import config
from servicios import storage
from servicios.errores import ErrorServicio


def test_blob_simulado():
    nombre = storage.guardar_imagen("../../nota.jpg", b"foto")
    assert nombre.endswith(".jpg")
    assert (storage.CARPETA / nombre).read_bytes() == b"foto"


def test_falta_variable_activa_simulacion(monkeypatch):
    monkeypatch.delenv("MODO_SIMULADO")
    monkeypatch.setattr(config, "AZURE_STORAGE_CONNECTION_STRING", "")
    monkeypatch.setattr(config, "AZURE_STORAGE_CONTAINER", "notas-prueba")
    assert storage.en_simulacion()


def configurar_cliente(monkeypatch):
    monkeypatch.delenv("MODO_SIMULADO")
    monkeypatch.setattr(config, "AZURE_STORAGE_CONNECTION_STRING", "cadena-de-prueba")
    monkeypatch.setattr(config, "AZURE_STORAGE_CONTAINER", "notas-prueba")
    fabrica = MagicMock()
    monkeypatch.setattr(storage.BlobServiceClient, "from_connection_string", fabrica)
    cliente = fabrica.return_value.__enter__.return_value
    subir = cliente.get_container_client.return_value.get_blob_client.return_value.upload_blob
    return fabrica, cliente, subir


def test_blob_real_usa_contenedor_y_subida_privada(monkeypatch):
    fabrica, cliente, subir = configurar_cliente(monkeypatch)
    nombre = storage.guardar_imagen("nota.png", b"foto")
    fabrica.assert_called_once_with(
        "cadena-de-prueba", retry_total=0, connection_timeout=5, read_timeout=25,
    )
    cliente.get_container_client.assert_called_once_with("notas-prueba")
    cliente.get_container_client.return_value.get_blob_client.assert_called_once_with(nombre)
    subir.assert_called_once_with(b"foto", overwrite=False)


def test_blob_real_traduce_error_de_credenciales(monkeypatch):
    _, _, subir = configurar_cliente(monkeypatch)
    error = HttpResponseError(message="detalle interno")
    error.status_code = 403
    subir.side_effect = error
    with pytest.raises(ErrorServicio, match="revisa la clave") as capturado:
        storage.guardar_imagen("nota.png", b"foto")
    assert "detalle interno" not in str(capturado.value)


def test_expediente_simulado():
    import json
    nombre_json = storage.guardar_expediente("abc123.jpg", {"tipo": "baja", "ocr": "Texto"})
    assert nombre_json == "abc123.json"
    datos = json.loads((storage.CARPETA / nombre_json).read_text(encoding="utf-8"))
    assert datos["tipo"] == "baja"
    assert datos["ocr"] == "Texto"


def test_expediente_real_sube_json(monkeypatch):
    import json
    _, _, subir = configurar_cliente(monkeypatch)
    nombre_json = storage.guardar_expediente("abc123.jpg", {"tipo": "consulta"})
    assert nombre_json == "abc123.json"
    subir.assert_called_once()
    args, kwargs = subir.call_args
    assert json.loads(args[0].decode("utf-8")) == {"tipo": "consulta"}
    assert kwargs["overwrite"] is True
    assert kwargs["content_settings"].content_type == "application/json; charset=utf-8"


def test_listar_expedientes_simulados_ordenados_e_ignora_corruptos():
    storage.CARPETA.mkdir(exist_ok=True)
    (storage.CARPETA / "foto.jpg").write_bytes(b"jpg")
    (storage.CARPETA / "corrupto.json").write_text("{no valido", encoding="utf-8")
    (storage.CARPETA / "exp1.json").write_text(
        json.dumps({"fecha_utc": "2026-12-06T10:00:00+00:00", "tipo": "queja"}),
        encoding="utf-8",
    )
    (storage.CARPETA / "exp2.json").write_text(
        json.dumps({"fecha_utc": "2026-12-07T12:00:00+00:00", "tipo": "baja"}),
        encoding="utf-8",
    )

    resultado = storage.listar_expedientes()
    assert [item["nombre_json"] for item in resultado] == ["exp2.json", "exp1.json"]
    assert resultado[0]["tipo"] == "baja"


def test_leer_expediente_simulado_y_errores():
    storage.guardar_expediente("nota1.jpg", {"tipo": "consulta", "fecha_utc": "2026-12-07T09:00:00+00:00"})
    leido = storage.leer_expediente("nota1.json")
    assert leido["tipo"] == "consulta"
    assert leido["nombre_json"] == "nota1.json"

    with pytest.raises(ValueError):
        storage.leer_expediente("../otro.json")
    with pytest.raises(ValueError):
        storage.leer_expediente("archivo.txt")
    with pytest.raises(FileNotFoundError):
        storage.leer_expediente("inexistente.json")


def test_listar_y_leer_expediente_azure_mock(monkeypatch):
    _, cliente, _ = configurar_cliente(monkeypatch)
    contenedor = cliente.get_container_client.return_value

    blob_jpg = MagicMock(name="foto.jpg", last_modified=datetime(2026, 12, 7, tzinfo=timezone.utc))
    blob_jpg.name = "foto.jpg"
    blob_old = MagicMock(last_modified=datetime(2026, 12, 6, tzinfo=timezone.utc))
    blob_old.name = "old_1.json"
    blob_new = MagicMock(last_modified=datetime(2026, 12, 7, tzinfo=timezone.utc))
    blob_new.name = "new_2.json"
    contenedor.list_blobs.return_value = [blob_old, blob_jpg, blob_new]

    def descargar(nombre):
        mock_blob = MagicMock()
        if nombre == "new_2.json":
            mock_blob.download_blob.return_value.readall.return_value = json.dumps(
                {"fecha_utc": "2026-12-07T10:00:00Z", "tipo": "baja"}
            ).encode("utf-8")
        elif nombre == "old_1.json":
            mock_blob.download_blob.return_value.readall.return_value = json.dumps(
                {"fecha_utc": "2026-12-06T10:00:00Z", "tipo": "queja"}
            ).encode("utf-8")
        else:
            mock_blob.download_blob.side_effect = ResourceNotFoundError("no existe")
        return mock_blob

    contenedor.get_blob_client.side_effect = descargar

    lista = storage.listar_expedientes()
    assert [item["nombre_json"] for item in lista] == ["new_2.json", "old_1.json"]

    exp = storage.leer_expediente("new_2.json")
    assert exp["tipo"] == "baja"

    with pytest.raises(FileNotFoundError):
        storage.leer_expediente("faltante.json")
