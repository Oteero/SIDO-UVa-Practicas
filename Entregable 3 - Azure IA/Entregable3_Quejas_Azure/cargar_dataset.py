import csv
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import config
from servicios import db, storage


def cargar():
    with db.conexion_compartida():
        db.inicializar_esquema()
        ruta_csv = config.BASE / "datos" / "quejas_dataset.csv"
        ruta_eval = config.BASE / "datos" / "evaluacion.csv"

        evaluaciones = {}
        if ruta_eval.is_file():
            with ruta_eval.open("r", encoding="utf-8", newline="") as f:
                for fila in csv.DictReader(f):
                    evaluaciones[fila["codigo_externo"]] = fila

        nuevas = 0
        existentes = 0
        eval_insertadas = 0

        with ruta_csv.open("r", encoding="utf-8", newline="") as f:
            for fila in csv.DictReader(f):
                codigo = fila["codigo_externo"].strip()
                ya = db._ejecutar_consulta(
                    "SELECT id FROM quejas WHERE codigo_externo = %s", (codigo,), fetch="one"
                )
                if ya:
                    id_queja = ya["id"]
                    existentes += 1
                else:
                    url_blob = None
                    texto_original = fila.get("texto_original") or None
                    if fila["formato"] == "foto":
                        ruta_foto = config.BASE / fila["ruta_foto"]
                        datos_img = ruta_foto.read_bytes()
                        url_blob = storage.subir_foto(ruta_foto.name, datos_img)
                        texto_original = None

                    id_queja, _ = db.insertar_queja(
                        {
                            "codigo_externo": codigo,
                            "formato": fila["formato"],
                            "texto_original": texto_original,
                            "url_blob": url_blob,
                            "fecha": fila.get("fecha") or None,
                            "canal": fila.get("canal") or None,
                            "producto": fila.get("producto") or None,
                            "condicion_foto": fila.get("condicion_foto") or None,
                            "idioma_esperado": fila.get("idioma_origen") or None,
                            "procesada": 0,
                        }
                    )
                    nuevas += 1

                if codigo in evaluaciones:
                    ev = evaluaciones[codigo]
                    db.insertar_evaluacion(
                        id_queja,
                        ev["tipo_correcto"].strip(),
                        (ev.get("texto_correcto") or "").strip() or None,
                    )
                    eval_insertadas += 1

    print(
        f"Carga completada -> Nuevas: {nuevas} | Ya existentes: {existentes} | "
        f"Filas en evaluacion: {eval_insertadas}"
    )


if __name__ == "__main__":
    cargar()
