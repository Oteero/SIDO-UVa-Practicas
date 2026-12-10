import base64
from datetime import date
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
import hashlib
from html import unescape
from io import BytesIO
import imaplib
from pathlib import Path
import re

from PIL import Image, ImageOps, UnidentifiedImageError

import config
from servicios import clasificador_ia, db, language, storage, traductor, vision
from servicios.errores import ErrorServicio

CORREO_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
REF_NUM_RE = re.compile(r"\b(?:\+?\d[\d\s-]{7,}\d|[A-Za-z0-9]{12,})\b")
ETIQUETA_HTML_RE = re.compile(r"<[^>]+>")


def anonimizar_texto(texto: str) -> str:
    """Enmascara correos, URLs y teléfonos/identificadores largos antes de almacenar."""
    limpio = CORREO_RE.sub("[correo]", texto or "")
    limpio = URL_RE.sub("[enlace]", limpio)
    limpio = REF_NUM_RE.sub("[referencia]", limpio)
    return re.sub(r"\s+", " ", limpio).strip()


def codigo_desde_message_id(message_id: str, semilla: str = "") -> str:
    """Genera un código externo estable e idempotente a partir del Message-ID."""
    base = (message_id or semilla or "sin-id").strip().encode("utf-8", errors="ignore")
    huella = hashlib.sha1(base).hexdigest()[:10].upper()
    return f"MAIL-{huella}"


def _html_a_texto(html: str) -> str:
    sin_script = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", html or "")
    return unescape(ETIQUETA_HTML_RE.sub(" ", sin_script))


def _normalizar_fecha(valor: str | None) -> str:
    if not valor:
        return date.today().isoformat()
    texto = str(valor).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto):
        return texto
    try:
        return parsedate_to_datetime(texto).date().isoformat()
    except (TypeError, ValueError, IndexError):
        return date.today().isoformat()


def _validar_imagen_bytes(raw: bytes) -> bytes:
    if not raw or len(raw) > config.LIMITE_IMAGEN:
        raise ValueError("El adjunto de imagen excede el tamaño permitido.")
    try:
        with Image.open(BytesIO(raw)) as img:
            img.verify()
        with Image.open(BytesIO(raw)) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            salida = BytesIO()
            img.save(salida, format="JPEG", quality=88)
            return salida.getvalue()
    except (UnidentifiedImageError, OSError):
        raise ValueError("El adjunto no es una imagen JPEG o PNG válida.") from None


def parsear_eml_bytes(raw_bytes: bytes) -> dict:
    """Extrae asunto, cuerpo legible y primer adjunto JPEG/PNG de un archivo RFC-5322 (.eml)."""
    msg = BytesParser(policy=policy.default).parsebytes(raw_bytes)
    message_id = (msg.get("Message-ID") or "").strip()
    asunto = (msg.get("Subject") or "").strip()
    fecha = _normalizar_fecha(msg.get("Date"))

    partes_txt = []
    partes_html = []
    adjunto_bytes = None
    adjunto_nombre = None

    if msg.is_multipart():
        for parte in msg.walk():
            ctype = (parte.get_content_type() or "").lower()
            disposicion = (parte.get_content_disposition() or "").lower()
            if ctype in ("image/jpeg", "image/jpg", "image/png") and adjunto_bytes is None:
                payload = parte.get_payload(decode=True)
                if payload:
                    adjunto_bytes = payload
                    adjunto_nombre = parte.get_filename() or (
                        "adjunto.png" if ctype == "image/png" else "adjunto.jpg"
                    )
            elif disposicion != "attachment" and ctype == "text/plain":
                partes_txt.append(parte.get_content())
            elif disposicion != "attachment" and ctype == "text/html":
                partes_html.append(parte.get_content())
    else:
        ctype = (msg.get_content_type() or "").lower()
        contenido = msg.get_content()
        if ctype == "text/html":
            partes_html.append(contenido)
        else:
            partes_txt.append(contenido)

    cuerpo = "\n".join(p for p in partes_txt if p).strip()
    if not cuerpo and partes_html:
        cuerpo = _html_a_texto("\n".join(partes_html)).strip()

    texto_combinado = f"{asunto}. {cuerpo}".strip(" .") if asunto else cuerpo
    return {
        "message_id": message_id or hashlib.sha1(raw_bytes).hexdigest(),
        "asunto": asunto,
        "fecha": fecha,
        "cuerpo": texto_combinado,
        "producto": "general",
        "adjunto_bytes": adjunto_bytes,
        "adjunto_nombre": adjunto_nombre,
    }


def _analizar_queja_en_vivo(id_queja: int, formato: str, texto_base: str, texto_extraido: str | None) -> dict:
    tipos = db.mapa_tipos()
    trad = traductor.traducir_a_espanol(texto_base)
    texto_es = trad["texto_es"]
    lang_res = language.analizar_mensaje(texto_es)
    codigo_reglas, t_reglas = language.clasificar_por_reglas(texto_es)
    id_tipo_reglas = tipos.get(codigo_reglas, tipos["otros"])["id"]

    id_tipo_ia = None
    t_ia = None
    tokens_ia = 0
    codigo_ia = None
    try:
        codigo_ia, t_ia, tokens_ia = clasificador_ia.clasificar_con_ia(texto_es)
        id_tipo_ia = tipos.get(codigo_ia, tipos["otros"])["id"]
    except ErrorServicio:
        pass

    scores = lang_res["puntuaciones"]
    db.guardar_analisis(
        id_queja,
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
    return {
        "idioma": trad.get("idioma"),
        "etiqueta_sentimiento": lang_res["etiqueta"],
        "tipo_reglas": codigo_reglas,
        "tipo_ia": codigo_ia,
        "formato": formato,
    }


def ingestar_mensaje_dict(datos: dict, procesar_ahora: bool = False) -> dict:
    """Inserta de forma idempotente una queja recibida por correo (con texto o foto adjunta)."""
    asunto = (datos.get("asunto") or "").strip()
    cuerpo = (datos.get("cuerpo") or "").strip()
    texto_crudo = cuerpo if cuerpo else asunto
    if asunto and cuerpo and not cuerpo.lower().startswith(asunto.lower()):
        texto_crudo = f"{asunto}. {cuerpo}"
    texto_limpio = anonimizar_texto(texto_crudo)

    adjunto_bytes = datos.get("adjunto_bytes")
    if not adjunto_bytes and datos.get("adjunto_base64"):
        try:
            adjunto_bytes = base64.b64decode(datos["adjunto_base64"], validate=True)
        except Exception as exc:
            raise ValueError(f"adjunto_base64 no válido: {exc}") from None

    formato = "foto" if adjunto_bytes else "texto"
    if formato == "texto" and len(texto_limpio) < 8:
        raise ValueError("El correo no contiene texto suficiente ni fotografía adjunta.")

    codigo = codigo_desde_message_id(datos.get("message_id", ""), semilla=texto_limpio)
    fecha = _normalizar_fecha(datos.get("fecha"))
    producto = (datos.get("producto") or "general").strip() or "general"

    db.inicializar_esquema()
    existente = db._ejecutar_consulta(
        "SELECT id, formato FROM quejas WHERE codigo_externo = %s", (codigo,), fetch="one"
    )
    if existente:
        return {"id": existente["id"], "codigo_externo": codigo, "duplicado": True, "formato": existente["formato"]}

    url_blob = None
    texto_original = texto_limpio if formato == "texto" else None
    texto_para_analisis = texto_limpio
    texto_extraido = None

    if formato == "foto":
        img_limpia = _validar_imagen_bytes(adjunto_bytes)
        nombre_adj = datos.get("adjunto_nombre") or f"{codigo}.jpg"
        url_blob = storage.subir_foto(nombre_adj, img_limpia)
        if procesar_ahora:
            texto_extraido = vision.extraer_texto(img_limpia, nombre_referencia=nombre_adj)
            if not texto_extraido.strip():
                raise ErrorServicio("No se pudo extraer texto legible de la imagen adjunta.")
            texto_para_analisis = texto_extraido

    id_queja, insertada = db.insertar_queja(
        {
            "codigo_externo": codigo,
            "formato": formato,
            "texto_original": texto_original,
            "url_blob": url_blob,
            "fecha": fecha,
            "canal": "Correo electrónico",
            "producto": producto,
            "procesada": 0,
        }
    )

    resumen = {"id": id_queja, "codigo_externo": codigo, "duplicado": not insertada, "formato": formato}
    if procesar_ahora and insertada:
        resumen.update(_analizar_queja_en_vivo(id_queja, formato, texto_para_analisis, texto_extraido))
    return resumen


def importar_carpeta_eml(ruta_carpeta: Path, procesar_ahora: bool = False) -> dict:
    """Importa todos los ficheros .eml de una carpeta de forma idempotente."""
    carpeta = Path(ruta_carpeta)
    if not carpeta.is_dir():
        return {"encontrados": 0, "nuevas": 0, "duplicados": 0, "errores": 0, "items": []}

    archivos = sorted(carpeta.glob("*.eml"))
    nuevas = 0
    duplicados = 0
    errores = 0
    items = []
    with db.conexion_compartida():
        for ruta in archivos:
            try:
                datos = parsear_eml_bytes(ruta.read_bytes())
                res = ingestar_mensaje_dict(datos, procesar_ahora=procesar_ahora)
                items.append(res)
                if res["duplicado"]:
                    duplicados += 1
                else:
                    nuevas += 1
            except (ValueError, ErrorServicio, OSError) as exc:
                errores += 1
                items.append({"archivo": ruta.name, "error": str(exc)})
    return {
        "encontrados": len(archivos),
        "nuevas": nuevas,
        "duplicados": duplicados,
        "errores": errores,
        "items": items,
    }


def importar_imap(procesar_ahora: bool = False, limite: int = 25) -> dict:
    """Lee mensajes no leídos desde un buzón IMAP SSL configurado en variables de entorno."""
    if not all((config.IMAP_HOST, config.IMAP_USER, config.IMAP_PASSWORD)):
        raise ValueError("Configura IMAP_HOST, IMAP_USER e IMAP_PASSWORD para usar --imap.")

    nuevas = 0
    duplicados = 0
    errores = 0
    items = []
    with imaplib.IMAP4_SSL(config.IMAP_HOST, config.IMAP_PORT, timeout=20) as buzon:
        buzon.login(config.IMAP_USER, config.IMAP_PASSWORD)
        buzon.select(config.IMAP_FOLDER)
        estado, data = buzon.search(None, "UNSEEN")
        if estado != "OK":
            return {"encontrados": 0, "nuevas": 0, "duplicados": 0, "errores": 0, "items": []}
        ids = (data[0] or b"").split()[:limite]
        with db.conexion_compartida():
            for num in ids:
                est_f, msg_data = buzon.fetch(num, "(RFC822)")
                if est_f != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
                    continue
                try:
                    datos = parsear_eml_bytes(msg_data[0][1])
                    res = ingestar_mensaje_dict(datos, procesar_ahora=procesar_ahora)
                    items.append(res)
                    if res["duplicado"]:
                        duplicados += 1
                    else:
                        nuevas += 1
                except (ValueError, ErrorServicio) as exc:
                    errores += 1
                    items.append({"imap_id": num.decode(errors="ignore"), "error": str(exc)})
        return {
            "encontrados": len(ids),
            "nuevas": nuevas,
            "duplicados": duplicados,
            "errores": errores,
            "items": items,
        }
