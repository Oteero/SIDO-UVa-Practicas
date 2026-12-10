from collections import Counter
from contextlib import contextmanager
import json
from pathlib import Path
import re
import sqlite3
import threading
import time

import pymssql

import config
from servicios.errores import ErrorServicio

NOMBRE = "Azure SQL Database"
RUTA_SQLITE_LOCAL = config.BASE / "quejas_simulado.db"
_LOCAL = threading.local()

TABLAS_SQLITE = """
CREATE TABLE IF NOT EXISTS tipos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo TEXT NOT NULL UNIQUE,
    nombre TEXT NOT NULL,
    descripcion TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quejas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo_externo TEXT NOT NULL UNIQUE,
    formato TEXT NOT NULL,
    texto_original TEXT,
    url_blob TEXT,
    fecha TEXT,
    canal TEXT,
    producto TEXT,
    condicion_foto TEXT,
    idioma_esperado TEXT,
    procesada INTEGER NOT NULL DEFAULT 0,
    fecha_carga TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS analisis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    id_queja INTEGER NOT NULL UNIQUE,
    texto_extraido TEXT,
    idioma TEXT,
    confianza_idioma REAL,
    texto_es TEXT,
    sentimiento TEXT,
    etiqueta_sentimiento TEXT,
    score_positivo REAL,
    score_neutro REAL,
    score_negativo REAL,
    frases_clave TEXT,
    id_tipo INTEGER,
    id_tipo_ia INTEGER,
    metodo_clasificacion TEXT NOT NULL DEFAULT 'reglas',
    tiempo_reglas_ms REAL,
    tiempo_ia_ms REAL,
    tokens_ia INTEGER,
    fecha_analisis TEXT DEFAULT CURRENT_TIMESTAMP,
    error TEXT
);
CREATE TABLE IF NOT EXISTS evaluacion (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    id_queja INTEGER NOT NULL UNIQUE,
    tipo_correcto TEXT NOT NULL,
    texto_correcto TEXT
);
CREATE VIEW IF NOT EXISTS vw_quejas_powerbi AS
SELECT
    q.id AS id_queja,
    q.codigo_externo,
    q.fecha,
    substr(q.fecha, 1, 7) AS anio_mes,
    q.formato,
    CASE WHEN q.formato = 'foto' THEN 'Foto (OCR)' ELSE 'Texto' END AS formato_etiqueta,
    q.canal,
    q.producto,
    q.condicion_foto,
    q.procesada,
    UPPER(COALESCE(a.idioma, 'desc')) AS idioma,
    a.confianza_idioma,
    a.texto_es,
    a.sentimiento,
    COALESCE(a.etiqueta_sentimiento, 'Sin analizar') AS etiqueta_sentimiento,
    CASE WHEN a.sentimiento = 'negative' OR a.etiqueta_sentimiento = 'Negativo' THEN 1 ELSE 0 END AS es_negativa,
    a.score_positivo,
    a.score_neutro,
    a.score_negativo,
    COALESCE(t.codigo, 'sin_clasificar') AS tipo_reglas_codigo,
    COALESCE(t.nombre, 'Sin clasificar') AS tipo_reglas,
    COALESCE(tia.codigo, 'sin_ia') AS tipo_ia_codigo,
    COALESCE(tia.nombre, 'Sin clasificar IA') AS tipo_ia,
    a.metodo_clasificacion,
    a.tiempo_reglas_ms,
    a.tiempo_ia_ms,
    a.tokens_ia,
    ev.tipo_correcto,
    CASE WHEN ev.id IS NOT NULL THEN 1 ELSE 0 END AS en_evaluacion,
    CASE WHEN ev.id IS NOT NULL AND t.codigo = ev.tipo_correcto THEN 1 ELSE 0 END AS acierto_reglas,
    CASE WHEN ev.id IS NOT NULL AND tia.codigo = ev.tipo_correcto THEN 1 ELSE 0 END AS acierto_ia
FROM quejas q
LEFT JOIN analisis a ON a.id_queja = q.id
LEFT JOIN tipos t ON t.id = a.id_tipo
LEFT JOIN tipos tia ON tia.id = a.id_tipo_ia
LEFT JOIN evaluacion ev ON ev.id_queja = q.id
WHERE q.procesada = 1;
"""

SEED_TIPOS = (
    ("entrega", "Entrega", "Retrasos, extravíos, paquetes no recibidos o incidencias de transporte."),
    ("producto_defectuoso", "Producto defectuoso", "Artículos rotos, dañados, incompletos o distintos a lo anunciado."),
    ("facturacion", "Facturación", "Cobros indebidos, reembolsos pendientes, precios o devoluciones."),
    ("atencion_recibida", "Atención recibida", "Trato del soporte, falta de respuesta o cancelaciones mal gestionadas."),
    ("problema_tecnico", "Problema técnico", "Fallos de funcionamiento, calidad o averías al usar el producto o la web."),
    ("otros", "Otros", "Incidencias generales o comentarios negativos no cubiertos por las categorías anteriores."),
)


def en_simulacion():
    return config.usar_simulacion(
        config.AZURE_SQL_SERVER,
        config.AZURE_SQL_DATABASE,
        config.AZURE_SQL_USER,
        config.AZURE_SQL_PASSWORD,
    )


def conectar():
    if en_simulacion():
        conn = sqlite3.connect(RUTA_SQLITE_LOCAL)
        conn.row_factory = sqlite3.Row
        return conn

    ultimo_error = None
    for intento in range(4):
        try:
            return pymssql.connect(
                server=config.AZURE_SQL_SERVER,
                user=config.AZURE_SQL_USER,
                password=config.AZURE_SQL_PASSWORD,
                database=config.AZURE_SQL_DATABASE,
                timeout=45,
                login_timeout=45,
                charset="UTF-8",
            )
        except pymssql.Error as exc:
            ultimo_error = exc
            if intento < 3:
                time.sleep(8 * (intento + 1))
                continue
    raise ErrorServicio(f"{NOMBRE}: no se pudo conectar con la base de datos ({ultimo_error}).")


@contextmanager
def conexion_compartida():
    existente = getattr(_LOCAL, "conn", None)
    if existente is not None:
        yield existente
        return
    conn = conectar()
    _LOCAL.conn = conn
    try:
        yield conn
    finally:
        _LOCAL.conn = None
        try:
            conn.close()
        except Exception:
            pass


@contextmanager
def _usar_conexion():
    compartida = getattr(_LOCAL, "conn", None)
    if compartida is not None:
        yield compartida
        return
    conn = conectar()
    try:
        yield conn
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _ejecutar_consulta(sql_tsql, params=(), fetch="all", sqlite_sql=None):
    sim = en_simulacion()
    sql = sqlite_sql or (sql_tsql.replace("%s", "?") if sim else sql_tsql)
    with _usar_conexion() as conn:
        if sim:
            cur = conn.execute(sql, params)
            if fetch == "one":
                row = cur.fetchone()
                return dict(row) if row else None
            if fetch == "all":
                return [dict(row) for row in cur.fetchall()]
            conn.commit()
            return cur.lastrowid
        with conn.cursor(as_dict=True) as cur:
            cur.execute(sql, params)
            if fetch == "one":
                return cur.fetchone()
            if fetch == "all":
                return cur.fetchall()
            conn.commit()
            return None


def inicializar_esquema():
    if en_simulacion():
        with _usar_conexion() as conn:
            conn.executescript(TABLAS_SQLITE)
            for codigo, nombre, desc in SEED_TIPOS:
                conn.execute(
                    "INSERT OR IGNORE INTO tipos (codigo, nombre, descripcion) VALUES (?, ?, ?)",
                    (codigo, nombre, desc),
                )
            conn.commit()
        return

    schema = (config.BASE / "sql" / "schema.sql").read_text(encoding="utf-8")
    lotes = [b.strip() for b in re.split(r"(?im)^\s*GO\s*$", schema) if b.strip()]
    with _usar_conexion() as conn:
        with conn.cursor() as cur:
            for lote in lotes:
                cur.execute(lote)
        conn.commit()


def contar_vista_powerbi():
    tabla = "vw_quejas_powerbi" if en_simulacion() else "dbo.vw_quejas_powerbi"
    fila = _ejecutar_consulta(f"SELECT COUNT(*) AS total FROM {tabla}", fetch="one")
    return int((fila or {}).get("total", 0))


def mapa_tipos():
    filas = _ejecutar_consulta("SELECT id, codigo, nombre, descripcion FROM tipos ORDER BY id")
    return {fila["codigo"]: fila for fila in filas}


def insertar_queja(datos):
    sim = en_simulacion()
    existente = _ejecutar_consulta(
        "SELECT id, url_blob FROM quejas WHERE codigo_externo = %s",
        (datos["codigo_externo"],),
        fetch="one",
    )
    if existente:
        return existente["id"], False

    sql = """
        INSERT INTO quejas (
            codigo_externo, formato, texto_original, url_blob, fecha,
            canal, producto, condicion_foto, idioma_esperado, procesada
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    params = (
        datos["codigo_externo"],
        datos["formato"],
        datos.get("texto_original"),
        datos.get("url_blob"),
        datos.get("fecha"),
        datos.get("canal"),
        datos.get("producto"),
        datos.get("condicion_foto"),
        datos.get("idioma_esperado"),
        1 if datos.get("procesada") else 0,
    )
    if sim:
        id_nuevo = _ejecutar_consulta(sql, params, fetch="none")
        return id_nuevo, True

    with _usar_conexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql + "; SELECT SCOPE_IDENTITY();", params)
            id_nuevo = int(cur.fetchone()[0])
        conn.commit()
    return id_nuevo, True


def insertar_evaluacion(id_queja, tipo_correcto, texto_correcto=None):
    existente = _ejecutar_consulta(
        "SELECT id FROM evaluacion WHERE id_queja = %s",
        (id_queja,),
        fetch="one",
    )
    if existente:
        return
    _ejecutar_consulta(
        "INSERT INTO evaluacion (id_queja, tipo_correcto, texto_correcto) VALUES (%s, %s, %s)",
        (id_queja, tipo_correcto, texto_correcto),
        fetch="none",
    )


def obtener_pendientes():
    return _ejecutar_consulta(
        "SELECT id, codigo_externo, formato, texto_original, url_blob, idioma_esperado "
        "FROM quejas WHERE procesada = 0 ORDER BY id"
    )


def guardar_analisis(id_queja, res, marcar_procesada=True):
    existente = _ejecutar_consulta(
        "SELECT id FROM analisis WHERE id_queja = %s",
        (id_queja,),
        fetch="one",
    )
    frases_json = json.dumps(res.get("frases_clave") or [], ensure_ascii=False)
    if existente:
        _ejecutar_consulta(
            """
            UPDATE analisis SET
                texto_extraido = %s, idioma = %s, confianza_idioma = %s, texto_es = %s,
                sentimiento = %s, etiqueta_sentimiento = %s,
                score_positivo = %s, score_neutro = %s, score_negativo = %s,
                frases_clave = %s, id_tipo = %s, id_tipo_ia = %s,
                metodo_clasificacion = %s, tiempo_reglas_ms = %s, tiempo_ia_ms = %s,
                tokens_ia = %s, error = %s
            WHERE id_queja = %s
            """,
            (
                res.get("texto_extraido"), res.get("idioma"), res.get("confianza_idioma"),
                res.get("texto_es"), res.get("sentimiento"), res.get("etiqueta_sentimiento"),
                res.get("score_positivo"), res.get("score_neutro"), res.get("score_negativo"),
                frases_json, res.get("id_tipo"), res.get("id_tipo_ia"),
                res.get("metodo_clasificacion", "reglas+ia"),
                res.get("tiempo_reglas_ms"), res.get("tiempo_ia_ms"),
                res.get("tokens_ia"), res.get("error"), id_queja,
            ),
            fetch="none",
        )
    else:
        _ejecutar_consulta(
            """
            INSERT INTO analisis (
                id_queja, texto_extraido, idioma, confianza_idioma, texto_es,
                sentimiento, etiqueta_sentimiento, score_positivo, score_neutro, score_negativo,
                frases_clave, id_tipo, id_tipo_ia, metodo_clasificacion,
                tiempo_reglas_ms, tiempo_ia_ms, tokens_ia, error
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                id_queja, res.get("texto_extraido"), res.get("idioma"), res.get("confianza_idioma"),
                res.get("texto_es"), res.get("sentimiento"), res.get("etiqueta_sentimiento"),
                res.get("score_positivo"), res.get("score_neutro"), res.get("score_negativo"),
                frases_json, res.get("id_tipo"), res.get("id_tipo_ia"),
                res.get("metodo_clasificacion", "reglas+ia"),
                res.get("tiempo_reglas_ms"), res.get("tiempo_ia_ms"),
                res.get("tokens_ia"), res.get("error"),
            ),
            fetch="none",
        )
    if marcar_procesada:
        _ejecutar_consulta("UPDATE quejas SET procesada = 1 WHERE id = %s", (id_queja,), fetch="none")


def obtener_kpis_y_graficos():
    filas = _ejecutar_consulta(
        """
        SELECT
            q.id, q.formato, q.fecha, q.canal,
            a.idioma, a.etiqueta_sentimiento, a.sentimiento, a.frases_clave, a.error,
            t.codigo AS tipo_codigo, t.nombre AS tipo_nombre
        FROM quejas q
        LEFT JOIN analisis a ON a.id_queja = q.id
        LEFT JOIN tipos t ON t.id = a.id_tipo
        WHERE q.procesada = 1
        """
    )
    total = len(filas)
    por_tipo = Counter()
    por_sentimiento = Counter()
    por_idioma = Counter()
    por_formato = Counter()
    sentimiento_por_tipo = {}
    por_mes = Counter()
    frases = Counter()
    negativas = 0

    for f in filas:
        tipo = f["tipo_nombre"] or "Sin clasificar"
        sent = f["etiqueta_sentimiento"] or "Sin analizar"
        idioma = (f["idioma"] or "desc").upper()
        formato = "Foto (OCR)" if f["formato"] == "foto" else "Texto"

        por_tipo[tipo] += 1
        por_sentimiento[sent] += 1
        por_idioma[idioma] += 1
        por_formato[formato] += 1

        if f["sentimiento"] == "negative" or sent == "Negativo":
            negativas += 1

        cubo = sentimiento_por_tipo.setdefault(tipo, {"Positivo": 0, "Neutro": 0, "Negativo": 0, "Mixto": 0})
        if sent in cubo:
            cubo[sent] += 1

        if f["fecha"]:
            mes = str(f["fecha"])[:7]
            if len(mes) == 7:
                por_mes[mes] += 1

        if f["frases_clave"]:
            try:
                lista_frases = json.loads(f["frases_clave"])
                for frase in lista_frases:
                    limpia = str(frase).strip().lower()
                    if len(limpia) > 2:
                        frases[limpia] += 1
            except json.JSONDecodeError:
                pass

    pct_negativas = round((negativas * 100.0 / total), 1) if total else 0.0
    meses_ordenados = dict(sorted(por_mes.items()))
    return {
        "kpis": {
            "total": total,
            "idiomas": len(por_idioma),
            "texto": por_formato.get("Texto", 0),
            "foto": por_formato.get("Foto (OCR)", 0),
            "pct_negativas": pct_negativas,
            "negativas": negativas,
        },
        "por_tipo": dict(por_tipo.most_common()),
        "por_sentimiento": dict(por_sentimiento.most_common()),
        "por_idioma": dict(por_idioma.most_common()),
        "por_formato": dict(por_formato),
        "sentimiento_por_tipo": sentimiento_por_tipo,
        "por_mes": meses_ordenados,
        "frases_top": frases.most_common(15),
    }


def obtener_opciones_filtro():
    tipos = _ejecutar_consulta("SELECT codigo, nombre FROM tipos ORDER BY id")
    idiomas = _ejecutar_consulta(
        "SELECT DISTINCT idioma FROM analisis WHERE idioma IS NOT NULL ORDER BY idioma"
    )
    sentimientos = _ejecutar_consulta(
        "SELECT DISTINCT etiqueta_sentimiento FROM analisis WHERE etiqueta_sentimiento IS NOT NULL ORDER BY etiqueta_sentimiento"
    )
    return {
        "tipos": tipos,
        "idiomas": [r["idioma"] for r in idiomas],
        "sentimientos": [r["etiqueta_sentimiento"] for r in sentimientos],
    }


def listar_quejas(tipo="", sentimiento="", idioma="", formato="", limite=200):
    condiciones = ["q.procesada = 1"]
    params = []
    if tipo:
        condiciones.append("t.codigo = %s")
        params.append(tipo)
    if sentimiento:
        condiciones.append("a.etiqueta_sentimiento = %s")
        params.append(sentimiento)
    if idioma:
        condiciones.append("a.idioma = %s")
        params.append(idioma)
    if formato:
        condiciones.append("q.formato = %s")
        params.append(formato)

    where_sql = " AND ".join(condiciones)
    top_clause = "" if en_simulacion() else f"TOP {int(limite)} "
    limit_clause = f" LIMIT {int(limite)}" if en_simulacion() else ""
    sql = f"""
        SELECT {top_clause}
            q.id, q.codigo_externo, q.formato, q.texto_original, q.url_blob,
            q.fecha, q.canal, q.producto, q.condicion_foto,
            a.texto_extraido, a.idioma, a.texto_es, a.sentimiento, a.etiqueta_sentimiento,
            a.score_negativo, a.frases_clave, a.error,
            t.codigo AS tipo_codigo, t.nombre AS tipo_nombre,
            tia.codigo AS tipo_ia_codigo, tia.nombre AS tipo_ia_nombre
        FROM quejas q
        LEFT JOIN analisis a ON a.id_queja = q.id
        LEFT JOIN tipos t ON t.id = a.id_tipo
        LEFT JOIN tipos tia ON tia.id = a.id_tipo_ia
        WHERE {where_sql}
        ORDER BY q.fecha DESC, q.id DESC
        {limit_clause}
    """
    filas = _ejecutar_consulta(sql, tuple(params))
    for fila in filas:
        try:
            fila["frases_lista"] = json.loads(fila.get("frases_clave") or "[]")
        except json.JSONDecodeError:
            fila["frases_lista"] = []
    return filas


def obtener_queja_detalle(id_queja):
    fila = _ejecutar_consulta(
        """
        SELECT
            q.id, q.codigo_externo, q.formato, q.texto_original, q.url_blob,
            q.fecha, q.canal, q.producto, q.condicion_foto, q.idioma_esperado,
            a.texto_extraido, a.idioma, a.confianza_idioma, a.texto_es,
            a.sentimiento, a.etiqueta_sentimiento,
            a.score_positivo, a.score_neutro, a.score_negativo,
            a.frases_clave, a.metodo_clasificacion,
            a.tiempo_reglas_ms, a.tiempo_ia_ms, a.tokens_ia, a.fecha_analisis, a.error,
            t.codigo AS tipo_codigo, t.nombre AS tipo_nombre,
            tia.codigo AS tipo_ia_codigo, tia.nombre AS tipo_ia_nombre,
            ev.tipo_correcto, ev.texto_correcto
        FROM quejas q
        LEFT JOIN analisis a ON a.id_queja = q.id
        LEFT JOIN tipos t ON t.id = a.id_tipo
        LEFT JOIN tipos tia ON tia.id = a.id_tipo_ia
        LEFT JOIN evaluacion ev ON ev.id_queja = q.id
        WHERE q.id = %s
        """,
        (id_queja,),
        fetch="one",
    )
    if fila:
        try:
            fila["frases_lista"] = json.loads(fila.get("frases_clave") or "[]")
        except json.JSONDecodeError:
            fila["frases_lista"] = []
    return fila


def obtener_datos_evaluacion():
    return _ejecutar_consulta(
        """
        SELECT
            q.id, q.codigo_externo, q.formato, q.condicion_foto,
            ev.tipo_correcto, ev.texto_correcto,
            a.texto_extraido, a.idioma, a.tiempo_reglas_ms, a.tiempo_ia_ms, a.tokens_ia,
            t.codigo AS tipo_reglas,
            tia.codigo AS tipo_ia
        FROM evaluacion ev
        JOIN quejas q ON q.id = ev.id_queja
        LEFT JOIN analisis a ON a.id_queja = q.id
        LEFT JOIN tipos t ON t.id = a.id_tipo
        LEFT JOIN tipos tia ON tia.id = a.id_tipo_ia
        ORDER BY q.id
        """
    )
