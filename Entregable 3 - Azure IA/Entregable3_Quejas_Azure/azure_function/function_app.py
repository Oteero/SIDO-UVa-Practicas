from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import sys

import azure.functions as func

RAIZ = Path(__file__).resolve().parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from procesar import procesar_lote
from servicios import identidad

app = func.FunctionApp()


@app.timer_trigger(schedule="0 */30 * * * *", arg_name="myTimer", run_on_startup=False)
def procesar_lote_timer(myTimer: func.TimerRequest) -> None:
    if myTimer.past_due:
        logging.warning("El temporizador de procesar_lote_timer se ejecutó con retraso.")
    resumen = procesar_lote(con_ia=True, tamano_lote=10)
    logging.info("Lote programado completado: %s", json.dumps(resumen, ensure_ascii=False))


@app.route(route="procesar-lote", methods=["GET", "POST"], auth_level=func.AuthLevel.FUNCTION)
def procesar_lote_http(req: func.HttpRequest) -> func.HttpResponse:
    sin_ia = (req.params.get("sin_ia") or "").strip() == "1"
    resumen = procesar_lote(con_ia=not sin_ia, tamano_lote=10)
    carga = {
        "estado": "ok",
        "resumen": resumen,
        "autenticacion": identidad.estado_autenticacion(),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
    return func.HttpResponse(
        json.dumps(carga, ensure_ascii=False),
        status_code=200,
        mimetype="application/json; charset=utf-8",
    )
