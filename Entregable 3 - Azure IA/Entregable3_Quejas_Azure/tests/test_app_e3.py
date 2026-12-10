from io import BytesIO
from PIL import Image
import pytest

from app import app
from servicios import db, storage


@pytest.fixture
def cliente():
    with app.test_client() as c:
        yield c


def _poblar_bd_demo():
    db.inicializar_esquema()
    tipos = db.mapa_tipos()

    blob = storage.subir_foto("muestra.jpg", b"jpegdata")
    id_foto, _ = db.insertar_queja(
        {
            "codigo_externo": "DEMO-FOTO-1",
            "formato": "foto",
            "url_blob": blob,
            "fecha": "2018-04-12",
            "canal": "Carta",
            "producto": "electronics",
            "condicion_foto": "limpia",
        }
    )
    db.guardar_analisis(
        id_foto,
        {
            "texto_extraido": "El pedido llegó roto",
            "idioma": "es",
            "confianza_idioma": 0.99,
            "texto_es": "El pedido llegó roto",
            "sentimiento": "negative",
            "etiqueta_sentimiento": "Negativo",
            "score_positivo": 0.01,
            "score_neutro": 0.09,
            "score_negativo": 0.90,
            "frases_clave": ["pedido roto"],
            "id_tipo": tipos["producto_defectuoso"]["id"],
            "id_tipo_ia": tipos["producto_defectuoso"]["id"],
            "tiempo_reglas_ms": 0.4,
            "tiempo_ia_ms": 150.0,
            "tokens_ia": 95,
        },
    )

    id_txt, _ = db.insertar_queja(
        {
            "codigo_externo": "DEMO-TXT-2",
            "formato": "texto",
            "texto_original": "My package never arrived",
            "fecha": "2018-05-01",
            "canal": "Web",
            "producto": "books",
        }
    )
    db.guardar_analisis(
        id_txt,
        {
            "idioma": "en",
            "confianza_idioma": 0.99,
            "texto_es": "Mi paquete nunca llegó",
            "sentimiento": "negative",
            "etiqueta_sentimiento": "Negativo",
            "score_positivo": 0.02,
            "score_neutro": 0.10,
            "score_negativo": 0.88,
            "frases_clave": ["paquete"],
            "id_tipo": tipos["entrega"]["id"],
            "id_tipo_ia": tipos["entrega"]["id"],
            "tiempo_reglas_ms": 0.3,
            "tiempo_ia_ms": 140.0,
            "tokens_ia": 90,
        },
    )
    return id_foto, id_txt, blob


def test_dashboard_y_filtros_y_csv(cliente):
    id_foto, _, blob = _poblar_bd_demo()

    r = cliente.get("/")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "DEMO-FOTO-1" in html
    assert "DEMO-TXT-2" in html

    r_foto = cliente.get("/?formato=foto")
    assert r_foto.status_code == 200
    html_foto = r_foto.get_data(as_text=True)
    assert "DEMO-FOTO-1" in html_foto
    assert "DEMO-TXT-2" not in html_foto

    r_det = cliente.get(f"/queja/{id_foto}")
    assert r_det.status_code == 200
    assert "El pedido llegó roto" in r_det.get_data(as_text=True)

    r_img = cliente.get(f"/foto/{blob}")
    assert r_img.status_code == 200
    assert r_img.data == b"jpegdata"

    assert cliente.get("/foto/../secreto.jpg").status_code == 400
    assert cliente.get("/foto/inexistente.jpg").status_code == 404

    r_csv = cliente.get("/exportar.csv?formato=foto")
    assert r_csv.status_code == 200
    assert "text/csv" in r_csv.mimetype
    cuerpo = r_csv.get_data(as_text=True)
    assert "DEMO-FOTO-1" in cuerpo
    assert "DEMO-TXT-2" not in cuerpo


def test_alta_nueva_queja_texto_y_foto(cliente):
    r_txt = cliente.post(
        "/nueva",
        data={
            "formato": "texto",
            "canal": "Email",
            "producto": "home",
            "texto": "Me cobraron dos veces la factura mensual y necesito reembolso.",
        },
        follow_redirects=True,
    )
    assert r_txt.status_code == 200
    assert "Facturación" in r_txt.get_data(as_text=True)

    buf = BytesIO()
    Image.new("RGB", (60, 40), "white").save(buf, "PNG")
    buf.seek(0)
    r_foto = cliente.post(
        "/nueva",
        data={
            "formato": "foto",
            "canal": "App",
            "producto": "audio",
            "imagen": (buf, "nota.png"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert r_foto.status_code == 200
    assert "El paquete llegó roto y tarde" in r_foto.get_data(as_text=True)
