from azure.ai.translation.text import TextTranslationClient
from azure.core.credentials import AzureKeyCredential

import config
from servicios import identidad
from servicios.errores import ErrorServicio, capturar_errores_azure, ejecutar_con_reintento

NOMBRE = "Azure AI Translator"


def _usa_mi():
    return (
        identidad.activa()
        and bool(config.TRANSLATOR_RESOURCE_ID)
        and bool(config.TRANSLATOR_REGION)
        and (not config.TRANSLATOR_KEY or bool(config.TRANSLATOR_RESOURCE_ID))
    )


def en_simulacion():
    if _usa_mi():
        return config.usar_simulacion(
            config.TRANSLATOR_ENDPOINT, config.TRANSLATOR_REGION, config.TRANSLATOR_RESOURCE_ID
        )
    return config.usar_simulacion(
        config.TRANSLATOR_ENDPOINT, config.TRANSLATOR_KEY, config.TRANSLATOR_REGION
    )


def _crear_cliente():
    if _usa_mi():
        return TextTranslationClient(
            endpoint=config.TRANSLATOR_ENDPOINT,
            credential=identidad.obtener_credencial(),
            region=config.TRANSLATOR_REGION,
            resource_id=config.TRANSLATOR_RESOURCE_ID,
            retry_total=0,
            connection_timeout=5,
            read_timeout=25,
        )
    return TextTranslationClient(
        endpoint=config.TRANSLATOR_ENDPOINT,
        credential=AzureKeyCredential(config.TRANSLATOR_KEY),
        region=config.TRANSLATOR_REGION,
        retry_total=0,
        connection_timeout=5,
        read_timeout=25,
    )


def traducir_a_espanol(texto, idioma_origen=None):
    if en_simulacion():
        return {
            "idioma": idioma_origen or "es",
            "confianza": 0.99,
            "texto_es": texto,
        }

    def _llamar():
        with _crear_cliente() as cliente:
            return cliente.translate([texto], to_language=["es"], from_language=idioma_origen)

    with capturar_errores_azure(NOMBRE):
        traducciones = ejecutar_con_reintento(_llamar, max_reintentos=4, espera_inicial=2.5)

    if not traducciones or not traducciones[0].translations:
        raise ErrorServicio(f"{NOMBRE}: no devolvió una traducción.")

    resultado = traducciones[0]
    deteccion = resultado.detected_language
    return {
        "idioma": deteccion.language if deteccion else idioma_origen,
        "confianza": float(deteccion.score) if deteccion and deteccion.score is not None else None,
        "texto_es": resultado.translations[0].text,
    }


def traducir_lote(textos, idioma_destino, idioma_origen="pt"):
    """Traduce un lote de textos desde `idioma_origen` hacia `idioma_destino`."""
    if not textos:
        return []
    if en_simulacion():
        return list(textos)

    resultados = []
    for inicio in range(0, len(textos), 25):
        bloque = textos[inicio : inicio + 25]

        def _llamar():
            with _crear_cliente() as cliente:
                return cliente.translate(bloque, to_language=[idioma_destino], from_language=idioma_origen)

        with capturar_errores_azure(NOMBRE):
            resp = ejecutar_con_reintento(_llamar, max_reintentos=4, espera_inicial=2.5)
        for item in resp:
            if not item.translations:
                raise ErrorServicio(f"{NOMBRE}: traducción vacía en lote.")
            resultados.append(item.translations[0].text)
    return resultados
