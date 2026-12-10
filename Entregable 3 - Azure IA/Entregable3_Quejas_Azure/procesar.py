import argparse
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from servicios import clasificador_ia, db, language, storage, traductor, vision
from servicios.errores import ErrorServicio


def procesar_lote(con_ia=True, tamano_lote=10):
    with db.conexion_compartida():
        return _ejecutar_lote(con_ia=con_ia, tamano_lote=tamano_lote)


def _ejecutar_lote(con_ia=True, tamano_lote=10):
    db.inicializar_esquema()
    tipos = db.mapa_tipos()
    pendientes = db.obtener_pendientes()
    total = len(pendientes)
    if total == 0:
        print("No hay quejas pendientes (procesada = 0).")
        return {"procesadas": 0, "errores": 0, "tokens_ia": 0}

    print(f"Procesando {total} quejas pendientes en lotes de {tamano_lote}...")
    procesadas = 0
    errores = 0
    tokens_totales = 0

    for inicio in range(0, total, tamano_lote):
        bloque = pendientes[inicio : inicio + tamano_lote]
        preparadas = []

        for fila in bloque:
            id_q = fila["id"]
            try:
                if fila["formato"] == "foto":
                    img = storage.leer_foto(fila["url_blob"])
                    texto_base = vision.extraer_texto(img, nombre_referencia=fila["url_blob"])
                    texto_extraido = texto_base
                else:
                    texto_base = fila["texto_original"] or ""
                    texto_extraido = None

                if not texto_base.strip():
                    raise ErrorServicio("No se pudo obtener texto de la queja (OCR vacío).")

                trad = traductor.traducir_a_espanol(texto_base)
                preparadas.append(
                    {
                        "fila": fila,
                        "texto_extraido": texto_extraido,
                        "trad": trad,
                    }
                )
            except (ErrorServicio, FileNotFoundError, ValueError) as exc:
                db.guardar_analisis(
                    id_q,
                    {
                        "texto_extraido": None,
                        "error": str(exc)[:490],
                        "metodo_clasificacion": "error",
                    },
                    marcar_procesada=True,
                )
                errores += 1

        if preparadas:
            textos_es = [item["trad"]["texto_es"] for item in preparadas]
            try:
                analisis_lote = language.analizar_lote(textos_es, tamano_lote=tamano_lote)
            except ErrorServicio as exc:
                for item in preparadas:
                    db.guardar_analisis(
                        item["fila"]["id"],
                        {
                            "texto_extraido": item["texto_extraido"],
                            "idioma": item["trad"].get("idioma"),
                            "confianza_idioma": item["trad"].get("confianza"),
                            "texto_es": item["trad"].get("texto_es"),
                            "error": str(exc)[:490],
                            "metodo_clasificacion": "error",
                        },
                        marcar_procesada=True,
                    )
                    errores += 1
                continue

            for item, lang_res in zip(preparadas, analisis_lote):
                id_q = item["fila"]["id"]
                texto_es = item["trad"]["texto_es"]
                codigo_reglas, t_reglas = language.clasificar_por_reglas(texto_es)
                id_tipo_reglas = tipos.get(codigo_reglas, tipos["otros"])["id"]

                id_tipo_ia = None
                t_ia = None
                tokens_ia = 0
                metodo = "reglas"
                if con_ia:
                    try:
                        codigo_ia, t_ia, tokens_ia = clasificador_ia.clasificar_con_ia(texto_es)
                        id_tipo_ia = tipos.get(codigo_ia, tipos["otros"])["id"]
                        tokens_totales += tokens_ia
                        metodo = "reglas+ia"
                    except ErrorServicio:
                        id_tipo_ia = None

                scores = lang_res["puntuaciones"]
                db.guardar_analisis(
                    id_q,
                    {
                        "texto_extraido": item["texto_extraido"],
                        "idioma": item["trad"].get("idioma"),
                        "confianza_idioma": item["trad"].get("confianza"),
                        "texto_es": texto_es,
                        "sentimiento": lang_res["sentimiento"],
                        "etiqueta_sentimiento": lang_res["etiqueta"],
                        "score_positivo": scores["Positivo"],
                        "score_neutro": scores["Neutro"],
                        "score_negativo": scores["Negativo"],
                        "frases_clave": lang_res["frases"],
                        "id_tipo": id_tipo_reglas,
                        "id_tipo_ia": id_tipo_ia,
                        "metodo_clasificacion": metodo,
                        "tiempo_reglas_ms": t_reglas,
                        "tiempo_ia_ms": t_ia,
                        "tokens_ia": tokens_ia,
                        "error": None,
                    },
                    marcar_procesada=True,
                )
                procesadas += 1

        print(
            f"  Progreso: {min(inicio + tamano_lote, total)}/{total} "
            f"(ok={procesadas}, err={errores}, tokens_ia={tokens_totales})"
        )

    return {"procesadas": procesadas, "errores": errores, "tokens_ia": tokens_totales}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Procesamiento por lotes de quejas en Azure")
    parser.add_argument("--sin-ia", action="store_true", help="Ejecutar solo clasificación por reglas")
    parser.add_argument("--lote", type=int, default=10, help="Tamaño de lote para Azure AI Language")
    args = parser.parse_args()
    resumen = procesar_lote(con_ia=not args.sin_ia, tamano_lote=args.lote)
    print(f"Proceso finalizado: {resumen}")
