import csv
from datetime import date
from io import BytesIO, StringIO
import json
from pathlib import Path
import secrets
from urllib import error as urlerror
from urllib import request as urlrequest
from uuid import uuid4

from flask import Flask, Response, jsonify, redirect, render_template, request, url_for
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.exceptions import RequestEntityTooLarge

import config
from servicios import clasificador_ia, correo, db, identidad, language, storage, traductor, vision
from servicios.errores import ErrorServicio

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = config.LIMITE_PETICION


def avisos_simulacion():
    servicios = [db, storage, vision, traductor, language, clasificador_ia]
    return [s.NOMBRE for s in servicios if s.en_simulacion()]


def _validar_imagen(archivo):
    datos = archivo.read()
    if not datos or len(datos) > config.LIMITE_IMAGEN:
        raise ValueError("La imagen debe ocupar entre 1 byte y 20 MB.")
    try:
        with Image.open(BytesIO(datos)) as img:
            img.verify()
        with Image.open(BytesIO(datos)) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            salida = BytesIO()
            img.save(salida, format="JPEG", quality=88)
            return salida.getvalue()
    except (UnidentifiedImageError, OSError):
        raise ValueError("El archivo subido no es una imagen JPEG o PNG válida.") from None


@app.route("/")
def dashboard():
    filtros = {
        "tipo": request.args.get("tipo", "").strip(),
        "sentimiento": request.args.get("sentimiento", "").strip(),
        "idioma": request.args.get("idioma", "").strip(),
        "formato": request.args.get("formato", "").strip(),
    }
    error = None
    datos_panel = {
        "kpis": {"total": 0, "idiomas": 0, "texto": 0, "foto": 0, "pct_negativas": 0.0, "negativas": 0},
        "por_tipo": {},
        "por_sentimiento": {},
        "por_idioma": {},
        "por_formato": {},
        "sentimiento_por_tipo": {},
        "por_mes": {},
        "frases_top": [],
    }
    opciones = {"tipos": [], "idiomas": [], "sentimientos": []}
    quejas = []

    try:
        with db.conexion_compartida():
            datos_panel = db.obtener_kpis_y_graficos()
            opciones = db.obtener_opciones_filtro()
            quejas = db.listar_quejas(**filtros, limite=200)
    except ErrorServicio as exc:
        error = str(exc)

    return render_template(
        "dashboard.html",
        panel=datos_panel,
        opciones=opciones,
        filtros=filtros,
        quejas=quejas,
        avisos=avisos_simulacion(),
        error=error,
    )


@app.route("/queja/<int:id_queja>")
def detalle_queja(id_queja):
    try:
        queja = db.obtener_queja_detalle(id_queja)
    except ErrorServicio as exc:
        return render_template("detalle.html", queja=None, error=str(exc), avisos=avisos_simulacion()), 502

    if not queja:
        return Response("Queja no encontrada.", status=404, mimetype="text/plain; charset=utf-8")
    return render_template("detalle.html", queja=queja, error=None, avisos=avisos_simulacion())


@app.route("/foto/<path:nombre_blob>")
def ver_foto(nombre_blob):
    try:
        datos = storage.leer_foto(nombre_blob)
    except ValueError:
        return Response("Nombre de imagen no válido.", status=400, mimetype="text/plain; charset=utf-8")
    except FileNotFoundError:
        return Response("Imagen no encontrada.", status=404, mimetype="text/plain; charset=utf-8")
    except ErrorServicio as exc:
        return Response(str(exc), status=502, mimetype="text/plain; charset=utf-8")

    mimetype = "image/png" if nombre_blob.lower().endswith(".png") else "image/jpeg"
    return Response(datos, status=200, mimetype=mimetype)


@app.route("/nueva", methods=["GET", "POST"])
def nueva_queja():
    if request.method == "GET":
        return render_template("nueva_queja.html", error=None, avisos=avisos_simulacion())

    formato = request.form.get("formato", "texto").strip()
    canal = request.form.get("canal", "Web corporativa").strip() or "Web corporativa"
    producto = request.form.get("producto", "general").strip() or "general"
    texto_form = request.form.get("texto", "").strip()
    archivo = request.files.get("imagen")

    try:
        with db.conexion_compartida():
            db.inicializar_esquema()
            tipos = db.mapa_tipos()
        codigo_externo = f"LIVE-{uuid4().hex[:8].upper()}"

        if formato == "foto":
            if not archivo or not archivo.filename:
                raise ValueError("Selecciona una fotografía en formato JPEG o PNG.")
            img_bytes = _validar_imagen(archivo)
            nombre_blob = storage.subir_foto(archivo.filename, img_bytes)
            texto_base = vision.extraer_texto(img_bytes, nombre_referencia=archivo.filename)
            if not texto_base.strip():
                raise ErrorServicio("No se pudo extraer texto legible de la imagen.")
            texto_extraido = texto_base
            texto_original = None
        else:
            if len(texto_form) < 8:
                raise ValueError("Introduce el texto de la queja (al menos 8 caracteres).")
            nombre_blob = None
            texto_base = texto_form
            texto_extraido = None
            texto_original = texto_form

        trad = traductor.traducir_a_espanol(texto_base)
        texto_es = trad["texto_es"]
        lang_res = language.analizar_mensaje(texto_es)
        codigo_reglas, t_reglas = language.clasificar_por_reglas(texto_es)
        id_tipo_reglas = tipos.get(codigo_reglas, tipos["otros"])["id"]

        id_tipo_ia = None
        t_ia = None
        tokens_ia = 0
        try:
            codigo_ia, t_ia, tokens_ia = clasificador_ia.clasificar_con_ia(texto_es)
            id_tipo_ia = tipos.get(codigo_ia, tipos["otros"])["id"]
        except ErrorServicio:
            pass

        with db.conexion_compartida():
            id_nuevo, _ = db.insertar_queja(
                {
                    "codigo_externo": codigo_externo,
                    "formato": "foto" if formato == "foto" else "texto",
                    "texto_original": texto_original,
                    "url_blob": nombre_blob,
                    "fecha": date.today().isoformat(),
                    "canal": canal,
                    "producto": producto,
                    "procesada": 0,
                }
            )
            scores = lang_res["puntuaciones"]
            db.guardar_analisis(
                id_nuevo,
                {
                    "texto_extraido": texto_extraido,
                    "idioma": trad.get("idioma"),
                    "confianza_idioma": trad.get("confianza"),
                    "texto_es": texto_es,
                    "sentimiento": lang_res["sentimiento"],
                    "etiqueta_sentimiento": lang_res["etiqueta"],
                    "score_positivo": scores["Positivo"],
                    "score_neutro": scores["Neutro"],
                    "score_negativo": scores["Negativo"],
                    "frases_clave": lang_res["frases"],
                    "id_tipo": id_tipo_reglas,
                    "id_tipo_ia": id_tipo_ia,
                    "metodo_clasificacion": "reglas+ia" if id_tipo_ia else "reglas",
                    "tiempo_reglas_ms": t_reglas,
                    "tiempo_ia_ms": t_ia,
                    "tokens_ia": tokens_ia,
                    "error": None,
                },
                marcar_procesada=True,
            )
        return redirect(url_for("detalle_queja", id_queja=id_nuevo))
    except (ValueError, ErrorServicio) as exc:
        estado = 400 if isinstance(exc, ValueError) else 502
        return render_template("nueva_queja.html", error=str(exc), avisos=avisos_simulacion()), estado


@app.route("/evaluacion")
def evaluacion():
    ruta_json = config.BASE / "datos" / "resultados_evaluacion.json"
    informe = None
    error = None
    if ruta_json.is_file():
        try:
            informe = json.loads(ruta_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            error = f"No se pudo leer el informe de evaluación: {exc}"
    else:
        try:
            from scripts.evaluar_calidad import evaluar
            informe = evaluar()
        except Exception as exc:
            error = f"No hay datos de evaluación disponibles aún ({exc})."

    return render_template("evaluacion.html", informe=informe, error=error, avisos=avisos_simulacion())


@app.route("/exportar.csv")
def exportar_csv():
    filtros = {
        "tipo": request.args.get("tipo", "").strip(),
        "sentimiento": request.args.get("sentimiento", "").strip(),
        "idioma": request.args.get("idioma", "").strip(),
        "formato": request.args.get("formato", "").strip(),
    }
    try:
        quejas = db.listar_quejas(**filtros, limite=500)
    except ErrorServicio as exc:
        return Response(str(exc), status=502, mimetype="text/plain; charset=utf-8")

    salida = StringIO()
    salida.write("\ufeff")
    writer = csv.writer(salida, delimiter=";")
    writer.writerow(
        [
            "id", "codigo", "fecha", "formato", "canal", "producto",
            "idioma", "sentimiento", "tipo_reglas", "tipo_ia", "texto_es", "frases_clave",
        ]
    )
    for q in quejas:
        writer.writerow(
            [
                q["id"],
                q["codigo_externo"],
                q["fecha"] or "",
                q["formato"],
                q["canal"] or "",
                q["producto"] or "",
                q["idioma"] or "",
                q["etiqueta_sentimiento"] or "",
                q["tipo_nombre"] or "",
                q["tipo_ia_nombre"] or "",
                (q["texto_es"] or "").replace("\n", " "),
                ", ".join(q.get("frases_lista") or []),
            ]
        )

    return Response(
        salida.getvalue(),
        status=200,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="quejas_analizadas.csv"'},
    )


@app.route("/extras")
def vista_extras():
    return _renderizar_extras()


@app.route("/extras/probar-function", methods=["POST"])
def probar_function():
    resultado = None
    error = None
    if not config.AZURE_FUNCTION_URL:
        resultado = {
            "estado_http": "Simulado / No configurada",
            "cuerpo": json.dumps(
                {"estado": "no_configurada", "detalle": "Configura AZURE_FUNCTION_URL para invocar la Function remota."},
                ensure_ascii=False,
                indent=2,
            ),
        }
    else:
        url = config.AZURE_FUNCTION_URL
        headers = {"Accept": "application/json"}
        if config.AZURE_FUNCTION_KEY:
            headers["x-functions-key"] = config.AZURE_FUNCTION_KEY
        req = urlrequest.Request(url, headers=headers, method="GET")
        try:
            with urlrequest.urlopen(req, timeout=35) as resp:
                cuerpo_raw = resp.read().decode("utf-8", errors="replace")
                try:
                    cuerpo = json.dumps(json.loads(cuerpo_raw), ensure_ascii=False, indent=2)
                except json.JSONDecodeError:
                    cuerpo = cuerpo_raw
                resultado = {"estado_http": f"HTTP {resp.status}", "cuerpo": cuerpo}
        except urlerror.HTTPError as exc:
            resultado = {"estado_http": f"HTTP {exc.code}", "cuerpo": exc.read().decode("utf-8", errors="replace")}
        except Exception as exc:
            error = f"No se pudo conectar con Azure Function: {exc}"
    return _renderizar_extras(resultado_function=resultado, error_extra=error)


def _renderizar_extras(resultado_function=None, error_extra=None):
    estados_auth = identidad.estado_autenticacion()
    mi_activos = sum(1 for e in estados_auth if e["modo"].startswith("Managed Identity"))
    carpeta_eml = config.BASE / "datos" / "correos_eml"
    total_eml = len(list(carpeta_eml.glob("*.eml"))) if carpeta_eml.is_dir() else 0
    total_vista_pbi = 0
    error = error_extra
    try:
        total_vista_pbi = db.contar_vista_powerbi()
    except ErrorServicio as exc:
        error = error or str(exc)
    return render_template(
        "extras.html",
        estados_auth=estados_auth,
        mi_activos=mi_activos,
        function_configurada=bool(config.AZURE_FUNCTION_URL),
        resultado_function=resultado_function,
        total_eml=total_eml,
        total_vista_pbi=total_vista_pbi,
        sql_server=config.AZURE_SQL_SERVER,
        sql_database=config.AZURE_SQL_DATABASE,
        avisos=avisos_simulacion(),
        error=error,
    )


@app.route("/api/webhook-correo", methods=["POST"])
def webhook_correo():
    if config.CORREO_WEBHOOK_TOKEN:
        token_recibido = request.headers.get("X-Webhook-Token", "").strip()
        if not token_recibido:
            auth = request.headers.get("Authorization", "")
            if auth.lower().startswith("bearer "):
                token_recibido = auth[7:].strip()
        if not token_recibido or not secrets.compare_digest(token_recibido, config.CORREO_WEBHOOK_TOKEN):
            return jsonify({"error": "Token de webhook no válido o ausente."}), 401

    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict) or not any(
        payload.get(k) for k in ("cuerpo", "asunto", "adjunto_base64")
    ):
        return jsonify({"error": "Se requiere un JSON con 'cuerpo', 'asunto' o 'adjunto_base64'."}), 400

    try:
        with db.conexion_compartida():
            resumen = correo.ingestar_mensaje_dict(payload, procesar_ahora=True)
        estado = 200 if resumen.get("duplicado") else 201
        return jsonify(resumen), estado
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except ErrorServicio as exc:
        return jsonify({"error": str(exc)}), 502


@app.errorhandler(RequestEntityTooLarge)
def archivo_demasiado_grande(_error):
    return render_template(
        "nueva_queja.html",
        error="La fotografía supera el límite de 20 MB.",
        avisos=avisos_simulacion(),
    ), 413
