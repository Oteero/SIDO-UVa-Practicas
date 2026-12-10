from contextlib import contextmanager
import time

from azure.core.exceptions import AzureError, HttpResponseError


class ErrorServicio(Exception):
    pass


def mensaje_http(servicio, estado):
    if estado in (401, 403):
        return f"{servicio}: revisa la clave, los permisos y la región del recurso."
    if estado == 404:
        return f"{servicio}: revisa el punto de conexión y que el recurso, contenedor o despliegue exista."
    if estado == 429:
        return f"{servicio}: límite de peticiones o cuota agotada (429). Espera y revisa la cuota en Azure."
    if estado in (400, 413, 415):
        return f"{servicio}: revisa la región, el formato y los límites de entrada del recurso."
    return f"{servicio}: el servicio no está disponible en este momento. Inténtalo de nuevo."


@contextmanager
def capturar_errores_azure(servicio):
    try:
        yield
    except HttpResponseError as error:
        raise ErrorServicio(mensaje_http(servicio, error.status_code)) from None
    except AzureError:
        raise ErrorServicio(mensaje_http(servicio, None)) from None
    except ValueError:
        raise ErrorServicio(f"{servicio}: revisa la configuración del recurso.") from None


def ejecutar_con_reintento(funcion, max_reintentos=4, espera_inicial=2.5):
    """Reintenta ante límites temporales 429 o 503 con backoff exponencial."""
    espera = espera_inicial
    for intento in range(max_reintentos + 1):
        try:
            return funcion()
        except HttpResponseError as error:
            if error.status_code in (429, 503) and intento < max_reintentos:
                retry_after = None
                if getattr(error, "response", None) and getattr(error.response, "headers", None):
                    raw = error.response.headers.get("Retry-After")
                    if raw and str(raw).isdigit():
                        retry_after = float(raw)
                time.sleep(retry_after or espera)
                espera *= 2
                continue
            raise
