import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import config
from servicios import db
from servicios.language import TIPOS_VALIDOS


def normalizar_palabras(texto):
    nfkd = unicodedata.normalize("NFKD", (texto or "").lower())
    sin_acentos = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.findall(r"\w+", sin_acentos)


def distancia_palabras(ref_palabras, hip_palabras):
    """Calcula la distancia de edición de Levenshtein a nivel de palabra."""
    n, m = len(ref_palabras), len(hip_palabras)
    dp = list(range(m + 1))
    for i in range(1, n + 1):
        prev = dp[0]
        dp[0] = i
        for j in range(1, m + 1):
            temp = dp[j]
            coste = 0 if ref_palabras[i - 1] == hip_palabras[j - 1] else 1
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev + coste)
            prev = temp
    return dp[m]


def construir_matriz(filas, campo_pred):
    matriz = {real: {pred: 0 for pred in TIPOS_VALIDOS} for real in TIPOS_VALIDOS}
    aciertos = 0
    total = 0
    for f in filas:
        real = f["tipo_correcto"]
        pred = f.get(campo_pred)
        if not real or not pred:
            continue
        total += 1
        if real in matriz and pred in matriz[real]:
            matriz[real][pred] += 1
        if real == pred:
            aciertos += 1
    acc = round((aciertos * 100.0 / total), 2) if total else 0.0
    return {"total": total, "aciertos": aciertos, "accuracy_pct": acc, "matriz": matriz}


def evaluar():
    filas = db.obtener_datos_evaluacion()
    reglas = construir_matriz(filas, "tipo_reglas")
    ia = construir_matriz(filas, "tipo_ia")

    tiempos_reglas = [float(f["tiempo_reglas_ms"]) for f in filas if f.get("tiempo_reglas_ms") is not None]
    tiempos_ia = [float(f["tiempo_ia_ms"]) for f in filas if f.get("tiempo_ia_ms") is not None]
    tokens_ia = [int(f["tokens_ia"]) for f in filas if f.get("tokens_ia") is not None]

    # Evaluación OCR sobre las fotos con texto_correcto
    ocr_casos = []
    por_condicion = defaultdict(lambda: {"casos": 0, "palabras_ref": 0, "errores": 0})
    total_palabras_ref = 0
    total_errores_ocr = 0

    for f in filas:
        ref = f.get("texto_correcto")
        if not ref:
            continue
        hip = f.get("texto_extraido") or ""
        p_ref = normalizar_palabras(ref)
        p_hip = normalizar_palabras(hip)
        errs = distancia_palabras(p_ref, p_hip)
        wer = round((errs * 100.0 / max(1, len(p_ref))), 2)
        prec_palabras = round(max(0.0, 100.0 - wer), 2)
        cond = f.get("condicion_foto") or "estandar"

        total_palabras_ref += len(p_ref)
        total_errores_ocr += errs
        por_condicion[cond]["casos"] += 1
        por_condicion[cond]["palabras_ref"] += len(p_ref)
        por_condicion[cond]["errores"] += errs

        ocr_casos.append(
            {
                "codigo_externo": f["codigo_externo"],
                "idioma": f.get("idioma") or "?",
                "condicion_foto": cond,
                "palabras_ref": len(p_ref),
                "palabras_erroneas": errs,
                "wer_pct": wer,
                "exactitud_palabras_pct": prec_palabras,
                "texto_referencia": ref,
                "texto_ocr": hip,
            }
        )

    resumen_cond = {}
    for cond, d in por_condicion.items():
        wer_c = round((d["errores"] * 100.0 / max(1, d["palabras_ref"])), 2)
        resumen_cond[cond] = {
            "casos": d["casos"],
            "palabras_ref": d["palabras_ref"],
            "errores": d["errores"],
            "wer_pct": wer_c,
            "exactitud_pct": round(max(0.0, 100.0 - wer_c), 2),
        }

    wer_global = round((total_errores_ocr * 100.0 / max(1, total_palabras_ref)), 2)
    informe = {
        "etiquetas_tipos": list(TIPOS_VALIDOS),
        "clasificacion": {
            "reglas": reglas,
            "ia": ia,
            "tiempo_medio_reglas_ms": round(sum(tiempos_reglas) / len(tiempos_reglas), 3) if tiempos_reglas else 0.0,
            "tiempo_medio_ia_ms": round(sum(tiempos_ia) / len(tiempos_ia), 2) if tiempos_ia else 0.0,
            "tokens_totales_muestra": sum(tokens_ia),
        },
        "ocr": {
            "total_fotos_evaluadas": len(ocr_casos),
            "palabras_referencia_total": total_palabras_ref,
            "palabras_erroneas_total": total_errores_ocr,
            "wer_global_pct": wer_global,
            "exactitud_global_pct": round(max(0.0, 100.0 - wer_global), 2),
            "por_condicion": resumen_cond,
            "casos": ocr_casos,
        },
    }

    destino = config.BASE / "datos" / "resultados_evaluacion.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"Evaluacion -> Reglas: {reglas['aciertos']}/{reglas['total']} ({reglas['accuracy_pct']}%) | "
        f"IA: {ia['aciertos']}/{ia['total']} ({ia['accuracy_pct']}%) | "
        f"OCR exactitud palabras: {informe['ocr']['exactitud_global_pct']}% ({len(ocr_casos)} fotos)"
    )
    return informe


if __name__ == "__main__":
    evaluar()
