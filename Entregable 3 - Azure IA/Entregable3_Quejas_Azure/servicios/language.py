import re
import time

from azure.ai.textanalytics import TextAnalyticsClient
from azure.core.credentials import AzureKeyCredential

import config
from servicios import identidad
from servicios.errores import capturar_errores_azure, ejecutar_con_reintento

NOMBRE = "Azure AI Language"

TIPOS_VALIDOS = (
    "entrega",
    "producto_defectuoso",
    "facturacion",
    "atencion_recibida",
    "problema_tecnico",
    "otros",
)

REGLAS_POR_TIPO = (
    (
        "facturacion",
        (
            "cobro", "cobraron", "cobrado", "factura", "nota fiscal", "reembolso", "reembolsado",
            "devolucion del dinero", "devolver el dinero", "devolvieron", "recuperar el dinero",
            "recuperar la cantidad", "cargo", "duplicado", "debito", "tarjeta", "pagado", "pague",
            "pagare", "pago", "importe", "boleto", "cupon", "descuento", "precio", "cuesta",
            "estafa", "financiero", "fiscal", "recibo", "comprobante",
        ),
    ),
    (
        "atencion_recibida",
        (
            "atencion", "soporte", "servicio al cliente", "respuesta", "contestar", "responde",
            "respondio", "han respondido", "grosero", "maleducado", "llamada", "telefono",
            "correo electronico", "emails", "chat", "sac", "reclamacion", "queja", "cancelar",
            "cancelacion", "nadie me atiende", "contactar", "contacte", "puesto en contacto",
            "explicacion", "posicion", "proveedor", "fabricante", "ayudan",
        ),
    ),
    (
        "problema_tecnico",
        (
            "no funciona", "dejo de funcionar", "no enciende", "averia", "fallo tecnico",
            "error", "bateria", "pantalla", "bluetooth", "wifi", "aplicacion", "app", "web",
            "pagina", "sitio", "sistema", "contrasena", "carga", "se apaga", "se traba",
            "instalable", "manual", "windows", "comunicacion", "disponible", "configuracion",
        ),
    ),
    (
        "producto_defectuoso",
        (
            "roto", "rota", "rotos", "danado", "danada", "defectuoso", "defectuosa", "defecto",
            "quebrado", "rayado", "abollado", "arrugadas", "incompleto", "incompleta", "faltan",
            "faltaba", "faltante", "falta", "perdidos", "echaba de menos", "equivocado",
            "diferente", "distinto", "falso", "imitacion", "usado", "sucio", "golpeado",
            "mala calidad", "menor calidad", "calidad", "pobre", "mal estado", "embalaje abierto",
            "no es original", "color", "talla", "pequena", "caducado", "vapor", "agua",
            "mismo que el anunciado", "coincide", "no me gusto", "aspecto muy extrano",
        ),
    ),
    (
        "entrega",
        (
            "entrega", "entregado", "entregaron", "entregar", "entregaran", "llega", "llegado",
            "llego", "no ha llegado", "no llego", "retraso", "retrasado", "tardo", "tardanza",
            "demora", "paquete", "envio", "correo", "correos", "transportista", "mensajeria",
            "plazo", "fecha limite", "programado", "extraviado", "perdido", "domicilio",
            "direccion", "sigo esperando", "sin recibir", "no recibi", "no he recibido",
            "no fue entregado", "no entregaron", "recibido", "unidades", "unidad", "en camino",
        ),
    ),
)

ETIQUETAS = {
    "positive": "Positivo",
    "neutral": "Neutro",
    "negative": "Negativo",
    "mixed": "Mixto",
}

FRASES_SIMULADAS = (
    "entrega", "paquete", "retraso", "producto defectuoso", "mala calidad",
    "reembolso", "factura", "atencion al cliente", "no funciona", "soporte tecnico",
)


def en_simulacion():
    if identidad.usar_identidad_cognitiva(config.LANGUAGE_ENDPOINT, config.LANGUAGE_KEY):
        return config.usar_simulacion(config.LANGUAGE_ENDPOINT)
    return config.usar_simulacion(config.LANGUAGE_ENDPOINT, config.LANGUAGE_KEY)


def _credencial():
    if identidad.usar_identidad_cognitiva(config.LANGUAGE_ENDPOINT, config.LANGUAGE_KEY):
        return identidad.obtener_credencial()
    return AzureKeyCredential(config.LANGUAGE_KEY)


def _normalizar(texto):
    reemplazos = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
    limpio = texto.translate(reemplazos).casefold()
    return " ".join(re.findall(r"\w+", limpio))


def contiene_expresiones(texto_normalizado, expresiones):
    pad = f" {texto_normalizado} "
    return [exp for exp in expresiones if f" {exp} " in pad]


def clasificar_por_reglas(texto_es):
    """Clasifica una queja en español en una de las 6 categorías del catálogo y mide el tiempo en ms."""
    inicio = time.perf_counter()
    normalizado = _normalizar(texto_es or "")

    mejor_tipo = "otros"
    mejor_puntaje = 0
    for codigo, expresiones in REGLAS_POR_TIPO:
        coincidencias = len(contiene_expresiones(normalizado, expresiones))
        if coincidencias > mejor_puntaje:
            mejor_puntaje = coincidencias
            mejor_tipo = codigo

    tiempo_ms = round((time.perf_counter() - inicio) * 1000.0, 3)
    return mejor_tipo, tiempo_ms


def _resultado_analisis(sentimiento, puntuaciones, frases):
    return {
        "sentimiento": sentimiento,
        "etiqueta": ETIQUETAS.get(sentimiento, "Neutro"),
        "puntuaciones": {
            "Positivo": float(puntuaciones[0]),
            "Neutro": float(puntuaciones[1]),
            "Negativo": float(puntuaciones[2]),
        },
        "frases": list(frases),
    }


def _analizar_simulado(texto_es):
    normalizado = _normalizar(texto_es or "")
    neg = len(contiene_expresiones(normalizado, ("malo", "roto", "tarde", "retraso", "pesimo", "no llego", "no funciona", "defecto")))
    pos = len(contiene_expresiones(normalizado, ("excelente", "genial", "gracias", "bueno", "rapido")))
    if neg >= pos:
        sent, scores = "negative", (0.04, 0.12, 0.84)
    elif pos > neg:
        sent, scores = "positive", (0.85, 0.10, 0.05)
    else:
        sent, scores = "neutral", (0.12, 0.76, 0.12)
    frases = [f for f in FRASES_SIMULADAS if f" {f} " in f" {normalizado} "]
    if not frases and texto_es:
        frases = [w for w in normalizado.split() if len(w) > 5][:3]
    return _resultado_analisis(sent, scores, frases)


def analizar_lote(textos_es, tamano_lote=10):
    """Analiza sentimiento y frases clave agrupando textos en bloques de hasta 10 documentos."""
    if not textos_es:
        return []
    if en_simulacion():
        return [_analizar_simulado(texto) for texto in textos_es]

    resultados = []
    for inicio in range(0, len(textos_es), tamano_lote):
        bloque = [t[:5000] if t else "Sin contenido." for t in textos_es[inicio : inicio + tamano_lote]]

        def _llamar():
            with TextAnalyticsClient(
                endpoint=config.LANGUAGE_ENDPOINT,
                credential=_credencial(),
                retry_total=0,
                connection_timeout=5,
                read_timeout=25,
            ) as cliente:
                sents = cliente.analyze_sentiment(bloque, language="es")
                frases = cliente.extract_key_phrases(bloque, language="es")
                return sents, frases

        with capturar_errores_azure(NOMBRE):
            sents, frases_docs = ejecutar_con_reintento(_llamar, max_reintentos=4, espera_inicial=3.0)

        for doc_s, doc_f in zip(sents, frases_docs):
            if doc_s.is_error:
                sentimiento, scores = "neutral", (0.0, 1.0, 0.0)
            else:
                cs = doc_s.confidence_scores
                sentimiento = doc_s.sentiment
                scores = (cs.positive, cs.neutral, cs.negative)
            frases = [] if doc_f.is_error else list(doc_f.key_phrases)
            resultados.append(_resultado_analisis(sentimiento, scores, frases))

        time.sleep(0.4)
    return resultados


def analizar_mensaje(texto_es):
    return analizar_lote([texto_es], tamano_lote=1)[0]
