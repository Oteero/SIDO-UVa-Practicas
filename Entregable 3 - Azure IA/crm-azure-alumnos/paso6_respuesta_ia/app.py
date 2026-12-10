from base64 import b64encode
from collections import Counter
from datetime import datetime, timezone
from io import BytesIO
import json

from flask import Flask, Response, render_template, request
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.exceptions import RequestEntityTooLarge

import config
from servicios import language, respuesta_ia, storage, traductor, vision
from servicios.errores import ErrorServicio

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = config.LIMITE_PETICION

FORMATOS = {
    "JPEG": {"jpg", "jpeg"},
    "PNG": {"png"},
    "BMP": {"bmp"},
    "TIFF": {"tif", "tiff"},
}


# ===== PASO 0 · Validar y previsualizar la imagen =====
def validar_imagen(archivo):
    if not archivo or not archivo.filename:
        raise ValueError("Selecciona una imagen para continuar.")

    nombre = archivo.filename
    extension = nombre.rsplit(".", 1)[-1].lower()
    if "." not in nombre or not any(extension in grupo for grupo in FORMATOS.values()):
        raise ValueError("Elige una imagen JPG, PNG, BMP o TIFF.")

    datos = archivo.read(config.LIMITE_IMAGEN)
    if len(datos) >= config.LIMITE_IMAGEN:
        raise ValueError("La imagen debe ocupar menos de 20 MB.")

    try:
        with Image.open(BytesIO(datos)) as imagen:
            if extension not in FORMATOS.get(imagen.format, set()):
                raise ValueError("La extensión no coincide con el formato de la imagen.")
            if not all(50 < lado < 16_000 for lado in imagen.size):
                raise ValueError("Cada lado de la imagen debe medir entre 51 y 15.999 píxeles.")
            if getattr(imagen, "n_frames", 1) > 1:
                raise ValueError("Sube una imagen de una sola página o fotograma.")
            imagen.load()
            vista = ImageOps.exif_transpose(imagen).convert("RGB")
            vista.thumbnail((1200, 1200))
            salida = BytesIO()
            vista.save(salida, "JPEG", quality=85)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError):
        raise ValueError("No hemos podido abrir la imagen. Prueba con otra foto.") from None

    previa = b64encode(salida.getvalue()).decode("ascii")
    return nombre, datos, previa


def avisos_simulacion():
    servicios = [storage, vision, traductor, language, respuesta_ia]
    return [servicio.NOMBRE for servicio in servicios if servicio.en_simulacion()]


def mostrar(resultado=None, error=None, estado=200):
    return render_template("index.html", resultado=resultado, error=error, avisos=avisos_simulacion()), estado


def resumir_expedientes(expedientes):
    total = len(expedientes)
    azure_real = sum(1 for exp in expedientes if not exp.get("servicios_simulados"))
    conteo_tipo = Counter((exp.get("tipo") or "sin clasificar") for exp in expedientes)
    conteo_sentimiento = Counter(
        ((exp.get("analisis") or {}).get("etiqueta") or "sin analizar") for exp in expedientes
    )
    conteo_idioma = Counter(
        ((exp.get("traduccion") or {}).get("idioma") or "desconocido") for exp in expedientes
    )
    tipo_principal = conteo_tipo.most_common(1)[0][0] if conteo_tipo else "—"
    return {
        "total": total,
        "azure_real": azure_real,
        "por_tipo": dict(conteo_tipo.most_common()),
        "tipo_principal": tipo_principal,
        "por_sentimiento": dict(conteo_sentimiento.most_common()),
        "por_idioma": dict(conteo_idioma.most_common()),
        "idiomas_unicos": len(conteo_idioma),
    }


@app.route("/", methods=["GET", "POST"])
def inicio():
    if request.method == "GET":
        return mostrar()
    try:
        nombre, datos, previa = validar_imagen(request.files.get("imagen"))
    except ValueError as error:
        return mostrar(error=str(error), estado=400)

    resultado = {"nombre": nombre, "previa": previa}
    try:
        procesar_nota(nombre, datos, resultado)
    except ErrorServicio as error:
        return mostrar(resultado, error=str(error), estado=502)
    return mostrar(resultado)


def guardar_expediente_actual(resultado):
    servicios = [storage, vision, traductor, language, respuesta_ia]
    expediente = {
        "fecha_utc": datetime.now(timezone.utc).isoformat(),
        "archivo_original": resultado.get("nombre"),
        "blob_imagen": resultado.get("blob"),
        "ocr": resultado.get("ocr"),
        "traduccion": resultado.get("traduccion"),
        "analisis": resultado.get("analisis"),
        "tipo": resultado.get("tipo"),
        "respuesta": resultado.get("respuesta"),
        "respuesta_es": resultado.get("respuesta_es"),
        "servicios_simulados": [servicio.NOMBRE for servicio in servicios if servicio.en_simulacion()],
    }
    resultado["expediente"] = storage.guardar_expediente(resultado["blob"], expediente)


def procesar_nota(nombre, datos, resultado):
    # ===== PARTE 1.1 · Guardar la imagen en Blob Storage =====
    resultado["blob"] = storage.guardar_imagen(nombre, datos)

    # ===== PARTE 1.2 · Leer el texto manuscrito =====
    resultado["ocr"] = vision.extraer_texto(nombre, datos)
    if not resultado["ocr"].strip():
        guardar_expediente_actual(resultado)
        return

    # ===== PARTE 1.2 · Detectar el idioma y traducir =====
    resultado["traduccion"] = traductor.traducir_a_espanol(resultado["ocr"])
    texto_es = resultado["traduccion"]["texto_es"]
    if not texto_es.strip():
        guardar_expediente_actual(resultado)
        return

    # ===== PARTE 2 · Analizar y clasificar el mensaje =====
    analisis = language.analizar_mensaje(texto_es)
    resultado["analisis"] = analisis
    resultado["tipo"] = language.clasificar_mensaje(texto_es, analisis["sentimiento"])

    # ===== EXTRA · Redactar en el idioma del cliente y traducir el borrador =====
    idioma = resultado["traduccion"]["idioma"]
    if not idioma:
        raise ErrorServicio("No se identificó el idioma del cliente para redactar una respuesta.")
    resultado["respuesta"] = respuesta_ia.generar_respuesta(resultado["ocr"], idioma, resultado["tipo"])
    if idioma.lower().split("-")[0] == "es":
        resultado["respuesta_es"] = resultado["respuesta"]
    else:
        traduccion = traductor.traducir_a_espanol(resultado["respuesta"], idioma)
        resultado["respuesta_es"] = traduccion["texto_es"]
    guardar_expediente_actual(resultado)


@app.route("/historial")
def historial():
    tipo_filtro = request.args.get("tipo", "").strip().lower()
    expedientes = []
    error = None
    estado = 200
    try:
        expedientes = storage.listar_expedientes(limite=50)
    except ErrorServicio as exc:
        error = str(exc)
        estado = 502

    resumen = resumir_expedientes(expedientes)
    filtrados = (
        [exp for exp in expedientes if (exp.get("tipo") or "").lower() == tipo_filtro]
        if tipo_filtro
        else expedientes
    )
    return render_template(
        "historial.html",
        expedientes=filtrados,
        resumen=resumen,
        tipo_filtro=tipo_filtro,
        avisos=avisos_simulacion(),
        error=error,
    ), estado


@app.route("/expediente/<path:nombre_json>")
def descargar_expediente(nombre_json):
    try:
        expediente = storage.leer_expediente(nombre_json)
    except ValueError:
        return Response("Nombre de expediente no válido.", status=400, mimetype="text/plain; charset=utf-8")
    except FileNotFoundError:
        return Response("Expediente no encontrado.", status=404, mimetype="text/plain; charset=utf-8")
    except ErrorServicio as exc:
        return Response(str(exc), status=502, mimetype="text/plain; charset=utf-8")

    cuerpo = json.dumps(expediente, ensure_ascii=False, indent=2)
    return Response(
        cuerpo,
        status=200,
        mimetype="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nombre_json}"'},
    )


@app.errorhandler(RequestEntityTooLarge)
def peticion_demasiado_grande(_error):
    return mostrar(error="La imagen debe ocupar menos de 20 MB.", estado=413)
