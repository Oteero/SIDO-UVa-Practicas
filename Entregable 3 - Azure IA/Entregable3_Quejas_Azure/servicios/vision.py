from pathlib import Path
import time

from azure.ai.vision.imageanalysis import ImageAnalysisClient
from azure.ai.vision.imageanalysis.models import VisualFeatures
from azure.core.credentials import AzureKeyCredential

import config
from servicios import identidad
from servicios.errores import capturar_errores_azure, ejecutar_con_reintento

NOMBRE = "Azure AI Vision"
MUESTRAS = config.BASE / "datos" / "ocr_simulado"
TEXTO_SIMULADO = "El paquete llegó roto y tarde. Solicito una solución urgente."


def en_simulacion():
    if identidad.usar_identidad_cognitiva(config.VISION_ENDPOINT, config.VISION_KEY):
        return config.usar_simulacion(config.VISION_ENDPOINT)
    return config.usar_simulacion(config.VISION_ENDPOINT, config.VISION_KEY)


def _credencial():
    if identidad.usar_identidad_cognitiva(config.VISION_ENDPOINT, config.VISION_KEY):
        return identidad.obtener_credencial()
    return AzureKeyCredential(config.VISION_KEY)


def extraer_texto(imagen_bytes, nombre_referencia=""):
    if en_simulacion():
        if nombre_referencia:
            ruta_txt = MUESTRAS / f"{Path(nombre_referencia).stem}.txt"
            if ruta_txt.is_file():
                return ruta_txt.read_text(encoding="utf-8").strip()
        return TEXTO_SIMULADO

    def _llamar():
        with ImageAnalysisClient(
            endpoint=config.VISION_ENDPOINT,
            credential=_credencial(),
            retry_total=0,
            connection_timeout=5,
            read_timeout=25,
        ) as cliente:
            return cliente.analyze(image_data=imagen_bytes, visual_features=[VisualFeatures.READ])

    with capturar_errores_azure(NOMBRE):
        resultado = ejecutar_con_reintento(_llamar, max_reintentos=4, espera_inicial=4.0)
        # Pausa breve para respetar el límite F0 (20 req/min)
        time.sleep(0.5)

    if resultado.read is None:
        return ""
    return "\n".join(linea.text for bloque in resultado.read.blocks for linea in bloque.lines)
