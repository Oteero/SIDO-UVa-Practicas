from scripts.evaluar_calidad import construir_matriz, distancia_palabras, evaluar, normalizar_palabras
from servicios import db, language


def test_reglas_cubren_las_seis_categorias():
    casos = [
        ("El paquete sigue retrasado y el transportista no llegó.", "entrega"),
        ("El producto llegó roto y muy dañado.", "producto_defectuoso"),
        ("Me hicieron un cobro duplicado en la tarjeta y quiero reembolso.", "facturacion"),
        ("Nadie me atiende en soporte y la atención recibida fue grosera.", "atencion_recibida"),
        ("La batería no carga y el dispositivo no funciona.", "problema_tecnico"),
        ("Experiencia decepcionante sin más detalles.", "otros"),
    ]
    for texto, esperado in casos:
        pred, ms = language.clasificar_por_reglas(texto)
        assert pred == esperado
        assert ms >= 0.0


def test_distancia_palabras_wer():
    ref = normalizar_palabras("El paquete llegó muy tarde ayer")
    hip = normalizar_palabras("El paquete llego tarde ayer")
    assert distancia_palabras(ref, hip) == 1


def test_evaluar_sobre_sqlite_simulado(monkeypatch, tmp_path):
    import config
    monkeypatch.setattr(config, "BASE", tmp_path)
    (tmp_path / "datos").mkdir(parents=True, exist_ok=True)

    db.inicializar_esquema()
    tipos = db.mapa_tipos()

    id1, _ = db.insertar_queja(
        {
            "codigo_externo": "T-1",
            "formato": "foto",
            "url_blob": "foto1.jpg",
            "fecha": "2018-03-10",
            "condicion_foto": "limpia",
        }
    )
    db.insertar_evaluacion(id1, "entrega", "El paquete llegó muy tarde")
    db.guardar_analisis(
        id1,
        {
            "texto_extraido": "El paquete llego tarde",
            "idioma": "es",
            "texto_es": "El paquete llegó muy tarde",
            "sentimiento": "negative",
            "etiqueta_sentimiento": "Negativo",
            "score_positivo": 0.02,
            "score_neutro": 0.08,
            "score_negativo": 0.90,
            "frases_clave": ["paquete"],
            "id_tipo": tipos["entrega"]["id"],
            "id_tipo_ia": tipos["entrega"]["id"],
            "tiempo_reglas_ms": 0.5,
            "tiempo_ia_ms": 210.0,
            "tokens_ia": 110,
        },
    )

    inf = evaluar()
    assert inf["clasificacion"]["reglas"]["accuracy_pct"] == 100.0
    assert inf["clasificacion"]["ia"]["accuracy_pct"] == 100.0
    assert inf["ocr"]["total_fotos_evaluadas"] == 1
    assert inf["ocr"]["palabras_erroneas_total"] == 1
    assert (tmp_path / "datos" / "resultados_evaluacion.json").is_file()
