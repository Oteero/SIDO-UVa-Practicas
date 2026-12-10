import re
import time
from urllib.parse import urlsplit

from openai import APIError, APIStatusError, OpenAI

import config
from servicios import identidad
from servicios.errores import ErrorServicio, mensaje_http
from servicios.language import TIPOS_VALIDOS, clasificar_por_reglas

NOMBRE = "Microsoft Foundry / Azure OpenAI"

INSTRUCCIONES_CLASIFICACION = (
    "Clasifica la queja en EXACTAMENTE UNO de estos códigos:\n"
    "entrega, producto_defectuoso, facturacion, atencion_recibida, problema_tecnico, otros.\n"
    "Responde solo con el código exacto, sin explicaciones ni puntuación."
)


def en_simulacion():
    if identidad.usar_identidad_cognitiva(config.AZURE_OPENAI_ENDPOINT, config.AZURE_OPENAI_API_KEY):
        return config.usar_simulacion(
            config.AZURE_OPENAI_ENDPOINT,
            config.AZURE_OPENAI_DEPLOYMENT_NAME,
            config.AZURE_OPENAI_API_VERSION,
        )
    return config.usar_simulacion(
        config.AZURE_OPENAI_ENDPOINT,
        config.AZURE_OPENAI_API_KEY,
        config.AZURE_OPENAI_DEPLOYMENT_NAME,
        config.AZURE_OPENAI_API_VERSION,
    )


def _api_key_o_token():
    if identidad.usar_identidad_cognitiva(config.AZURE_OPENAI_ENDPOINT, config.AZURE_OPENAI_API_KEY):
        return identidad.obtener_token_cognitivo()
    return config.AZURE_OPENAI_API_KEY


def url_api():
    endpoint = config.AZURE_OPENAI_ENDPOINT.rstrip("/")
    version = config.AZURE_OPENAI_API_VERSION
    url = urlsplit(endpoint)
    if url.scheme != "https" or not url.netloc or url.path or url.query or url.fragment:
        raise ErrorServicio(f"{NOMBRE}: usa el endpoint base HTTPS del recurso.")
    if not (version.startswith("v") and version[1:].isdigit()):
        raise ErrorServicio(f"{NOMBRE}: indica la versión de la API de Foundry, por ejemplo v1.")
    return f"{endpoint}/openai/{version}/"


def _normalizar_codigo(texto_salida):
    limpio = re.sub(r"[^a-z_]", "", (texto_salida or "").strip().lower())
    if limpio in TIPOS_VALIDOS:
        return limpio
    for codigo in TIPOS_VALIDOS:
        if codigo in (texto_salida or "").lower():
            return codigo
    return "otros"


def clasificar_con_ia(texto_es):
    """Clasifica la queja con Azure OpenAI y devuelve (codigo_tipo, tiempo_ms, total_tokens)."""
    if en_simulacion():
        codigo, _ = clasificar_por_reglas(texto_es)
        return codigo, 12.0, 0

    inicio = time.perf_counter()
    for intento in range(4):
        try:
            with OpenAI(
                base_url=url_api(),
                api_key=_api_key_o_token(),
                timeout=30,
                max_retries=0,
            ) as cliente:
                resultado = cliente.responses.create(
                    model=config.AZURE_OPENAI_DEPLOYMENT_NAME,
                    instructions=INSTRUCCIONES_CLASIFICACION,
                    input=(texto_es or "")[:600],
                    max_output_tokens=20,
                    store=False,
                )
            break
        except APIStatusError as error:
            if error.status_code in (429, 503) and intento < 3:
                time.sleep(2.5 * (2**intento))
                continue
            if error.code in {"content_filter", "ResponsibleAIPolicyViolation"}:
                return "otros", round((time.perf_counter() - inicio) * 1000.0, 2), 0
            raise ErrorServicio(mensaje_http(NOMBRE, error.status_code)) from None
        except APIError:
            if intento < 3:
                time.sleep(2.0)
                continue
            raise ErrorServicio(mensaje_http(NOMBRE, None)) from None

    tiempo_ms = round((time.perf_counter() - inicio) * 1000.0, 2)
    codigo = _normalizar_codigo(resultado.output_text)
    usage = getattr(resultado, "usage", None)
    tokens = int(getattr(usage, "total_tokens", 0) or 0)
    return codigo, tiempo_ms, tokens
