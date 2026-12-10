from io import BytesIO

import pytest
from PIL import Image

from app import app
import config


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("MODO_SIMULADO", "1")
    with app.test_client() as cliente:
        yield cliente


def imagen_de_prueba(formato="PNG", tamano=(80, 80)):
    archivo = BytesIO()
    Image.new("RGB", tamano, "white").save(archivo, formato)
    archivo.seek(0)
    return archivo


def test_carga_pagina(cliente):
    respuesta = cliente.get("/")
    assert respuesta.status_code == 200
    assert "Foto de la nota" in respuesta.get_data(as_text=True)


@pytest.mark.parametrize(("formato", "extension"), [
    ("JPEG", "jpg"), ("PNG", "png"), ("BMP", "bmp"), ("TIFF", "tiff"),
])
def test_sube_imagen_y_la_muestra(cliente, formato, extension):
    nombre = f"nota.{extension}"
    respuesta = cliente.post("/", data={"imagen": (imagen_de_prueba(formato), nombre)})
    html = respuesta.get_data(as_text=True)
    assert respuesta.status_code == 200
    assert "data:image/jpeg;base64," in html
    assert nombre in html


@pytest.mark.parametrize(("archivo", "nombre", "mensaje"), [
    (lambda: BytesIO(b"texto"), "nota.txt", "Elige una imagen"),
    (lambda: BytesIO(b"texto"), "nota.png", "No hemos podido abrir"),
    (imagen_de_prueba, "nota.jpg", "no coincide"),
    (lambda: imagen_de_prueba(tamano=(50, 80)), "nota.png", "Cada lado"),
])
def test_rechaza_entradas_invalidas(cliente, archivo, nombre, mensaje):
    respuesta = cliente.post("/", data={"imagen": (archivo(), nombre)})
    assert respuesta.status_code == 400
    assert mensaje in respuesta.get_data(as_text=True)


def test_rechaza_tiff_multipagina(cliente):
    archivo = BytesIO()
    pagina = Image.new("RGB", (80, 80), "white")
    pagina.save(archivo, "TIFF", save_all=True, append_images=[pagina])
    archivo.seek(0)
    respuesta = cliente.post("/", data={"imagen": (archivo, "nota.tiff")})
    assert respuesta.status_code == 400
    assert "una sola página" in respuesta.text


def test_falta_imagen(cliente):
    assert cliente.post("/").status_code == 400


def test_rechaza_imagen_al_limite(cliente, monkeypatch):
    datos = imagen_de_prueba().getvalue()
    monkeypatch.setattr(config, "LIMITE_IMAGEN", len(datos))
    respuesta = cliente.post("/", data={"imagen": (BytesIO(datos), "nota.png")})
    assert respuesta.status_code == 400
    assert "menos de 20 MB" in respuesta.get_data(as_text=True)


def test_rechaza_peticion_demasiado_grande(cliente, monkeypatch):
    monkeypatch.setitem(app.config, "MAX_CONTENT_LENGTH", 100)
    respuesta = cliente.post("/", data={"imagen": (imagen_de_prueba(), "nota.png")})
    assert respuesta.status_code == 413
    assert "menos de 20 MB" in respuesta.get_data(as_text=True)


def test_muestra_aviso_blob(cliente):
    assert "Modo simulado: sin conexión a Azure Blob Storage" in cliente.get("/").text


def test_error_de_servicio_conserva_imagen(cliente, monkeypatch):
    from servicios import storage
    from servicios.errores import ErrorServicio

    def fallar(*_args):
        raise ErrorServicio("Azure Blob Storage: revisa la clave.")

    monkeypatch.setattr(storage, "guardar_imagen", fallar)
    respuesta = cliente.post("/", data={"imagen": (imagen_de_prueba(), "nota.png")})
    assert respuesta.status_code == 502
    assert "revisa la clave" in respuesta.text
    assert "data:image/jpeg;base64," in respuesta.text


def test_muestra_ocr_simulado(cliente):
    respuesta = cliente.post("/", data={"imagen": (imagen_de_prueba(), "nota.png")})
    assert respuesta.status_code == 200
    assert "Modo simulado: sin conexión a Azure AI Vision" in respuesta.text
    assert "¿Cómo puedo consultar mi factura?" in respuesta.text


def test_muestra_idioma_y_traduccion(cliente):
    respuesta = cliente.post("/", data={"imagen": (imagen_de_prueba(), "complaint_en.png")})
    assert respuesta.status_code == 200
    assert "Modo simulado: sin conexión a Azure AI Translator" in respuesta.text
    assert "My router still does not work." in respuesta.text
    assert "Mi router sigue sin funcionar" in respuesta.text
    assert '<span class="etiqueta">en</span>' in respuesta.text


def test_muestra_analisis_y_tipo(cliente):
    respuesta = cliente.post("/", data={"imagen": (imagen_de_prueba(), "queja_es.png")})
    assert respuesta.status_code == 200
    assert "Modo simulado: sin conexión a Azure AI Language" in respuesta.text
    assert "<meter " in respuesta.text
    assert "Negativo" in respuesta.text
    assert '<li class="etiqueta">cargo duplicado</li>' in respuesta.text
    assert 'class="tipo tipo-queja"' in respuesta.text


@pytest.mark.parametrize(("muestra", "tipo", "original", "traduccion"), [
    ("queja_es", "queja", "Lamentamos las molestias.", "Lamentamos las molestias."),
    ("sugerencia_es", "sugerencia", "Gracias por compartir", "Gracias por compartir"),
    ("felicitacion_es", "felicitación", "Muchas gracias por tu reconocimiento", "Muchas gracias por tu reconocimiento"),
    ("complaint_en", "queja", "We are sorry for the inconvenience.", "Lamentamos las molestias."),
    ("suggestion_fr", "sugerencia", "Merci d’avoir partagé", "Gracias por compartir"),
    ("beschwerde_de", "queja", "Es tut uns leid", "Lamentamos las molestias."),
    ("consulta_it", "consulta", "Grazie per la tua domanda.", "Gracias por tu consulta."),
    ("dificil_es", "queja", "Lamentamos las molestias.", "Lamentamos las molestias."),
    ("baja_es", "baja", "Lamentamos que quieras darte de baja", "Lamentamos que quieras darte de baja"),
])
def test_flujo_completo_simulado(cliente, muestra, tipo, original, traduccion):
    import json
    import re
    from servicios import storage
    from servicios.vision import MUESTRAS

    # En un despliegue aislado también puede ejecutarse con una imagen de prueba.
    ruta = MUESTRAS.parent.parent / "muestras" / f"{muestra}.jpg"
    foto = BytesIO(ruta.read_bytes()) if ruta.is_file() else imagen_de_prueba()
    respuesta = cliente.post("/", data={"imagen": (foto, ruta.name)})
    html = respuesta.text
    assert respuesta.status_code == 200
    assert "Modo simulado: sin conexión a Microsoft Foundry / Azure OpenAI" in html
    assert f'class="tipo tipo-{tipo}"' in html
    assert "Borrador de respuesta al cliente" in html
    assert original in html
    assert traduccion in html
    assert "Expediente JSON:" in html

    coincidencia = re.search(r"Expediente JSON:\s*<code>([^<]+)</code>", html)
    assert coincidencia is not None
    expediente = json.loads((storage.CARPETA / coincidencia.group(1)).read_text(encoding="utf-8"))
    assert expediente["tipo"] == tipo
    assert expediente["archivo_original"] == ruta.name
    assert "previa" not in expediente


def test_historial_vacio_simulado(cliente):
    respuesta = cliente.get("/historial")
    assert respuesta.status_code == 200
    html = respuesta.get_data(as_text=True)
    assert "Historial y KPIs" in html
    assert "No hay expedientes registrados" in html


def test_historial_filtro_y_descarga_expediente(cliente):
    import json
    from servicios import storage

    storage.CARPETA.mkdir(exist_ok=True)
    storage.guardar_expediente(
        "caso_baja.jpg",
        {
            "fecha_utc": "2026-12-07T15:00:00+00:00",
            "archivo_original": "baja_es.jpg",
            "blob_imagen": "caso_baja.jpg",
            "ocr": "Quiero cancelar mi suscripción",
            "traduccion": {"idioma": "es", "confianza": 1.0, "texto_es": "Quiero cancelar mi suscripción"},
            "analisis": {"sentimiento": "negativo", "etiqueta": "negativo", "puntuaciones": {}, "frases": ["cancelar suscripción"]},
            "tipo": "baja",
            "respuesta": "Sentimos su baja.",
            "respuesta_es": "Sentimos su baja.",
            "servicios_simulados": ["Azure AI Vision"],
        },
    )
    storage.guardar_expediente(
        "caso_queja.jpg",
        {
            "fecha_utc": "2026-12-07T14:00:00+00:00",
            "archivo_original": "queja_fr.jpg",
            "blob_imagen": "caso_queja.jpg",
            "ocr": "Produit abîmé",
            "traduccion": {"idioma": "fr", "confianza": 0.99, "texto_es": "Producto dañado"},
            "analisis": {"sentimiento": "negativo", "etiqueta": "negativo", "puntuaciones": {}, "frases": ["producto dañado"]},
            "tipo": "queja",
            "respuesta": "Nous sommes désolés.",
            "respuesta_es": "Lo sentimos.",
            "servicios_simulados": [],
        },
    )

    resp_todo = cliente.get("/historial")
    assert resp_todo.status_code == 200
    html_todo = resp_todo.get_data(as_text=True)
    assert "baja_es.jpg" in html_todo
    assert "queja_fr.jpg" in html_todo
    assert "/expediente/caso_baja.json" in html_todo

    resp_baja = cliente.get("/historial?tipo=baja")
    assert resp_baja.status_code == 200
    html_baja = resp_baja.get_data(as_text=True)
    assert "baja_es.jpg" in html_baja
    assert "queja_fr.jpg" not in html_baja

    resp_json = cliente.get("/expediente/caso_baja.json")
    assert resp_json.status_code == 200
    assert resp_json.mimetype == "application/json"
    datos = json.loads(resp_json.get_data(as_text=True))
    assert datos["tipo"] == "baja"

    assert cliente.get("/expediente/no_existe.json").status_code == 404
    assert cliente.get("/expediente/mal.txt").status_code == 400
    assert cliente.get("/expediente/sub/otro.json").status_code == 400
