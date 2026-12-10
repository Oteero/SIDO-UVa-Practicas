import os
import threading
from urllib.parse import urlsplit

from azure.identity import DefaultAzureCredential

import config

SCOPE_COGNITIVE = "https://cognitiveservices.azure.com/.default"

_LOCK = threading.Lock()
_CREDENCIAL = None


def activa() -> bool:
    """Indica si Managed Identity (Entra ID) está activada fuera de modo simulado."""
    return config.AZURE_USE_MANAGED_IDENTITY and os.getenv("MODO_SIMULADO") != "1"


def obtener_credencial():
    """Devuelve una instancia compartida (thread-safe) de DefaultAzureCredential."""
    global _CREDENCIAL
    if _CREDENCIAL is None:
        with _LOCK:
            if _CREDENCIAL is None:
                _CREDENCIAL = DefaultAzureCredential()
    return _CREDENCIAL


def obtener_token_cognitivo() -> str:
    """Obtiene un Bearer token de Entra ID válido para Cognitive Services / Azure OpenAI."""
    return obtener_credencial().get_token(SCOPE_COGNITIVE).token


def tiene_subdominio_personalizado(endpoint: str) -> bool:
    """Entra ID en Cognitive Services requiere un subdominio personalizado (no endpoint regional genérico)."""
    host = urlsplit((endpoint or "").strip()).netloc.lower()
    return bool(host) and (
        host.endswith(".cognitiveservices.azure.com") or host.endswith(".openai.azure.com")
    )


def usar_identidad_cognitiva(endpoint: str, clave: str) -> bool:
    """Usa TokenCredential si Managed Identity está activa y el endpoint soporta Entra ID (o no hay clave)."""
    if not activa():
        return False
    if tiene_subdominio_personalizado(endpoint):
        return True
    return not bool((clave or "").strip())


def _modo_servicio(en_sim: bool, usa_mi: bool, nota_mi: str, nota_clave: str) -> dict:
    if en_sim:
        return {"modo": "Simulado", "clase": "aviso-tag", "detalle": "Ejecución local simulada"}
    if usa_mi:
        return {"modo": "Managed Identity (Entra ID)", "clase": "mi-tag", "detalle": nota_mi}
    return {"modo": "Clave / Cadena de conexión", "clase": "key-tag", "detalle": nota_clave}


def estado_autenticacion() -> list[dict]:
    """Resumen por servicio del método de autenticación activo en tiempo de ejecución."""
    sim_global = os.getenv("MODO_SIMULADO") == "1"
    mi_on = activa()

    blob_sim = sim_global or (
        not (mi_on and bool(config.AZURE_STORAGE_ACCOUNT_URL))
        and not bool(config.AZURE_STORAGE_CONNECTION_STRING)
    )
    blob_mi = mi_on and bool(config.AZURE_STORAGE_ACCOUNT_URL)

    vis_sim = sim_global or not bool(config.VISION_ENDPOINT) or (
        not usar_identidad_cognitiva(config.VISION_ENDPOINT, config.VISION_KEY)
        and not bool(config.VISION_KEY)
    )
    vis_mi = usar_identidad_cognitiva(config.VISION_ENDPOINT, config.VISION_KEY) and (
        not config.VISION_KEY or mi_on
    )

    trad_mi = mi_on and bool(config.TRANSLATOR_RESOURCE_ID) and bool(config.TRANSLATOR_REGION)
    trad_sim = sim_global or not bool(config.TRANSLATOR_ENDPOINT) or not bool(config.TRANSLATOR_REGION) or (
        not trad_mi and not bool(config.TRANSLATOR_KEY)
    )

    lang_mi = usar_identidad_cognitiva(config.LANGUAGE_ENDPOINT, config.LANGUAGE_KEY)
    lang_sim = sim_global or not bool(config.LANGUAGE_ENDPOINT) or (
        not lang_mi and not bool(config.LANGUAGE_KEY)
    )

    oai_mi = usar_identidad_cognitiva(config.AZURE_OPENAI_ENDPOINT, config.AZURE_OPENAI_API_KEY)
    oai_sim = sim_global or not all(
        (config.AZURE_OPENAI_ENDPOINT, config.AZURE_OPENAI_DEPLOYMENT_NAME, config.AZURE_OPENAI_API_VERSION)
    ) or (not oai_mi and not bool(config.AZURE_OPENAI_API_KEY))

    sql_sim = sim_global or not all(
        (config.AZURE_SQL_SERVER, config.AZURE_SQL_DATABASE, config.AZURE_SQL_USER, config.AZURE_SQL_PASSWORD)
    )

    return [
        {
            "servicio": "Azure Blob Storage",
            **_modo_servicio(
                blob_sim,
                blob_mi,
                "RBAC: Storage Blob Data Contributor (sin connection string)",
                "Cadena de conexión en App Settings",
            ),
        },
        {
            "servicio": "Azure AI Vision (OCR)",
            **_modo_servicio(
                vis_sim,
                vis_mi,
                "RBAC: Cognitive Services User + subdominio propio",
                "API Key regional",
            ),
        },
        {
            "servicio": "Azure AI Translator",
            **_modo_servicio(
                trad_sim,
                trad_mi,
                "RBAC: Cognitive Services User + Ocp-Apim-ResourceId",
                "API Key F0 (fallback compatible)",
            ),
        },
        {
            "servicio": "Azure AI Language",
            **_modo_servicio(
                lang_sim,
                lang_mi,
                "RBAC: Cognitive Services User + subdominio propio",
                "API Key F0",
            ),
        },
        {
            "servicio": "Azure OpenAI (gpt-4.1-mini)",
            **_modo_servicio(
                oai_sim,
                oai_mi,
                "RBAC: Cognitive Services OpenAI User + token Bearer Entra ID",
                "API Key S0",
            ),
        },
        {
            "servicio": "Azure SQL Database",
            **_modo_servicio(
                sql_sim,
                False,
                "Entra ID",
                "Usuario SQL (limitación de driver pymssql/FreeTDS sin Entra ID)",
            ),
        },
    ]
