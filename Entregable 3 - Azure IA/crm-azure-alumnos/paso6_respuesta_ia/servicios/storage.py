from datetime import datetime
import json
from pathlib import Path
import re
from uuid import uuid4

from azure.core.exceptions import ResourceNotFoundError
from azure.storage.blob import BlobServiceClient, ContentSettings

import config
from servicios.errores import ErrorServicio, capturar_errores_azure

NOMBRE = "Azure Blob Storage"
CARPETA = config.BASE / "uploads_simulado"
NOMBRE_JSON_RE = re.compile(r"^[a-zA-Z0-9_-]+\.json$")


def en_simulacion():
    return config.usar_simulacion(config.AZURE_STORAGE_CONNECTION_STRING, config.AZURE_STORAGE_CONTAINER)


def _guardar_local(nombre_archivo, datos, mensaje_error):
    try:
        CARPETA.mkdir(exist_ok=True)
        (CARPETA / nombre_archivo).write_bytes(datos)
    except OSError:
        raise ErrorServicio(f"{NOMBRE}: {mensaje_error}") from None


def _subir_blob(nombre_archivo, datos, **kwargs):
    with capturar_errores_azure(NOMBRE):
        with BlobServiceClient.from_connection_string(
            config.AZURE_STORAGE_CONNECTION_STRING, retry_total=0,
            connection_timeout=5, read_timeout=25,
        ) as servicio:
            contenedor = servicio.get_container_client(config.AZURE_STORAGE_CONTAINER)
            contenedor.get_blob_client(nombre_archivo).upload_blob(datos, **kwargs)


# ===== PARTE 1.1 · Guardar la imagen en Blob Storage =====
def guardar_imagen(nombre, datos):
    nombre_blob = f"{uuid4().hex}{Path(nombre).suffix.lower()}"
    if en_simulacion():
        _guardar_local(nombre_blob, datos, "no se pudo guardar la copia local.")
        return nombre_blob

    _subir_blob(nombre_blob, datos, overwrite=False)
    return nombre_blob


# ===== EXTRA · Guardar el expediente completo en JSON junto al JPG =====
def guardar_expediente(nombre_blob, expediente):
    nombre_json = f"{Path(nombre_blob).stem}.json"
    datos = json.dumps(expediente, ensure_ascii=False, indent=2).encode("utf-8")
    if en_simulacion():
        _guardar_local(nombre_json, datos, "no se pudo guardar el expediente local.")
        return nombre_json

    _subir_blob(
        nombre_json,
        datos,
        overwrite=True,
        content_settings=ContentSettings(content_type="application/json; charset=utf-8"),
    )
    return nombre_json


# ===== PERSONALIZACIÓN · Lectura e historial de expedientes =====
def validar_nombre_expediente(nombre_json):
    if not isinstance(nombre_json, str) or not NOMBRE_JSON_RE.fullmatch(nombre_json):
        raise ValueError("Nombre de expediente no válido.")
    return nombre_json


def _parsear_expediente(datos, nombre_json):
    try:
        contenido = json.loads(datos.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(contenido, dict):
        return None
    contenido.setdefault("nombre_json", nombre_json)
    return contenido


def _clave_blob(blob):
    mod = getattr(blob, "last_modified", None)
    return mod.isoformat() if isinstance(mod, datetime) else ""


def listar_expedientes(limite=50):
    expedientes = []
    if en_simulacion():
        if not CARPETA.exists():
            return []
        for ruta in CARPETA.iterdir():
            if not ruta.is_file() or not NOMBRE_JSON_RE.fullmatch(ruta.name):
                continue
            try:
                datos = ruta.read_bytes()
            except OSError:
                continue
            exp = _parsear_expediente(datos, ruta.name)
            if exp is not None:
                expedientes.append(exp)
        expedientes.sort(key=lambda item: str(item.get("fecha_utc") or ""), reverse=True)
        return expedientes[:limite]

    with capturar_errores_azure(NOMBRE):
        with BlobServiceClient.from_connection_string(
            config.AZURE_STORAGE_CONNECTION_STRING, retry_total=0,
            connection_timeout=5, read_timeout=25,
        ) as servicio:
            contenedor = servicio.get_container_client(config.AZURE_STORAGE_CONTAINER)
            blobs = [
                blob for blob in contenedor.list_blobs()
                if NOMBRE_JSON_RE.fullmatch(getattr(blob, "name", ""))
            ]
            blobs.sort(key=_clave_blob, reverse=True)
            for blob in blobs[:limite]:
                try:
                    datos = contenedor.get_blob_client(blob.name).download_blob().readall()
                except ResourceNotFoundError:
                    continue
                exp = _parsear_expediente(datos, blob.name)
                if exp is not None:
                    expedientes.append(exp)

    expedientes.sort(key=lambda item: str(item.get("fecha_utc") or ""), reverse=True)
    return expedientes[:limite]


def leer_expediente(nombre_json):
    validar_nombre_expediente(nombre_json)
    if en_simulacion():
        ruta = CARPETA / nombre_json
        if not ruta.is_file():
            raise FileNotFoundError(nombre_json)
        try:
            datos = ruta.read_bytes()
        except OSError:
            raise ErrorServicio(f"{NOMBRE}: no se pudo leer el expediente local.") from None
    else:
        with capturar_errores_azure(NOMBRE):
            with BlobServiceClient.from_connection_string(
                config.AZURE_STORAGE_CONNECTION_STRING, retry_total=0,
                connection_timeout=5, read_timeout=25,
            ) as servicio:
                contenedor = servicio.get_container_client(config.AZURE_STORAGE_CONTAINER)
                try:
                    datos = contenedor.get_blob_client(nombre_json).download_blob().readall()
                except ResourceNotFoundError:
                    raise FileNotFoundError(nombre_json) from None

    expediente = _parsear_expediente(datos, nombre_json)
    if expediente is None:
        raise ErrorServicio(f"{NOMBRE}: el expediente '{nombre_json}' no tiene un formato JSON válido.")
    return expediente
