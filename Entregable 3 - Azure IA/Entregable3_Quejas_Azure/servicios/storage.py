from pathlib import Path
import re
from uuid import uuid4

from azure.core.exceptions import ResourceNotFoundError
from azure.storage.blob import BlobServiceClient, ContentSettings

import config
from servicios import identidad
from servicios.errores import ErrorServicio, capturar_errores_azure

NOMBRE = "Azure Blob Storage"
CARPETA = config.BASE / "uploads_simulado"
NOMBRE_BLOB_RE = re.compile(r"^[a-zA-Z0-9_.-]+$")


def en_simulacion():
    if identidad.activa() and config.AZURE_STORAGE_ACCOUNT_URL and config.AZURE_STORAGE_CONTAINER:
        return config.usar_simulacion("ok")
    return config.usar_simulacion(
        config.AZURE_STORAGE_CONNECTION_STRING, config.AZURE_STORAGE_CONTAINER
    )


def _crear_cliente():
    if identidad.activa() and config.AZURE_STORAGE_ACCOUNT_URL:
        return BlobServiceClient(
            account_url=config.AZURE_STORAGE_ACCOUNT_URL,
            credential=identidad.obtener_credencial(),
            retry_total=0,
            connection_timeout=5,
            read_timeout=25,
        )
    return BlobServiceClient.from_connection_string(
        config.AZURE_STORAGE_CONNECTION_STRING,
        retry_total=0,
        connection_timeout=5,
        read_timeout=25,
    )


def validar_nombre_blob(nombre_blob):
    if (
        not isinstance(nombre_blob, str)
        or not NOMBRE_BLOB_RE.fullmatch(nombre_blob)
        or ".." in nombre_blob
    ):
        raise ValueError("Nombre de blob no válido.")
    return nombre_blob


def subir_foto(nombre_sugerido, datos):
    extension = Path(nombre_sugerido).suffix.lower() or ".jpg"
    stem = re.sub(r"[^a-zA-Z0-9_-]", "_", Path(nombre_sugerido).stem)[:40] or "queja"
    nombre_blob = f"{stem}_{uuid4().hex[:8]}{extension}"

    if en_simulacion():
        try:
            CARPETA.mkdir(parents=True, exist_ok=True)
            (CARPETA / nombre_blob).write_bytes(datos)
        except OSError:
            raise ErrorServicio(f"{NOMBRE}: no se pudo guardar la copia local.") from None
        return nombre_blob

    content_type = "image/png" if extension == ".png" else "image/jpeg"
    with capturar_errores_azure(NOMBRE):
        with _crear_cliente() as servicio:
            contenedor = servicio.get_container_client(config.AZURE_STORAGE_CONTAINER)
            contenedor.get_blob_client(nombre_blob).upload_blob(
                datos,
                overwrite=False,
                content_settings=ContentSettings(content_type=content_type),
            )
    return nombre_blob


def leer_foto(nombre_blob):
    validar_nombre_blob(nombre_blob)
    if en_simulacion():
        ruta = CARPETA / nombre_blob
        if not ruta.is_file():
            raise FileNotFoundError(nombre_blob)
        return ruta.read_bytes()

    with capturar_errores_azure(NOMBRE):
        with _crear_cliente() as servicio:
            contenedor = servicio.get_container_client(config.AZURE_STORAGE_CONTAINER)
            try:
                return contenedor.get_blob_client(nombre_blob).download_blob().readall()
            except ResourceNotFoundError:
                raise FileNotFoundError(nombre_blob) from None
