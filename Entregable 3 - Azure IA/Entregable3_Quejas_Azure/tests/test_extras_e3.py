import base64
from io import BytesIO
from pathlib import Path

from PIL import Image
import pytest

import config
from app import app
from servicios import correo, db, identidad


@pytest.fixture
def cliente():
    with app.test_client() as c:
        yield c


def test_vista_powerbi_sqlite():
    db.inicializar_esquema()
    tipos = db.mapa_tipos()
    id_q, _ = db.insertar_queja(
        {
            "codigo_externo": "PBI-TEST-1",
            "formato": "texto",
            "texto_original": "Mi paquete no ha llegado todavia",
            "fecha": "2018-06-10",
            "canal": "Web",
            "producto": "electronics",
        }
    )
    db.guardar_analisis(
        id_q,
        {
            "idioma": "es",
            "confianza_idioma": 0.99,
            "texto_es": "Mi paquete no ha llegado todavia",
            "sentimiento": "negative",
            "etiqueta_sentimiento": "Negativo",
            "score_positivo": 0.01,
            "score_neutro": 0.05,
            "score_negativo": 0.94,
            "frases_clave": ["paquete"],
            "id_tipo": tipos["entrega"]["id"],
            "id_tipo_ia": tipos["entrega"]["id"],
            "tiempo_reglas_ms": 0.1,
            "tiempo_ia_ms": 200.0,
            "tokens_ia": 80,
        },
        marcar_procesada=True,
    )
    db.insertar_evaluacion(id_q, "entrega")

    assert db.contar_vista_powerbi() == 1
    fila = db._ejecutar_consulta("SELECT * FROM vw_quejas_powerbi WHERE id_queja = %s", (id_q,), fetch="one")
    assert fila["anio_mes"] == "2018-06"
    assert fila["es_negativa"] == 1
    assert fila["acierto_reglas"] == 1
    assert fila["acierto_ia"] == 1


def test_importar_carpeta_eml_e_idempotencia(tmp_path):
    muestra_dir = config.BASE / "datos" / "correos_eml"
    res1 = correo.importar_carpeta_eml(muestra_dir, procesar_ahora=True)
    assert res1["encontrados"] == 2
    assert res1["nuevas"] == 2
    assert res1["duplicados"] == 0
    assert res1["errores"] == 0

    filas = db.listar_quejas(limite=20)
    assert len(filas) == 2
    canales = {f["canal"] for f in filas}
    assert canales == {"Correo electrónico"}
    textos = " ".join(f["texto_es"] or "" for f in filas)
    assert "[correo]" in textos
    assert "[enlace]" in textos
    assert "[referencia]" in textos
    assert "user@test.org" not in textos

    # Segunda pasada totalmente idempotente
    res2 = correo.importar_carpeta_eml(muestra_dir, procesar_ahora=True)
    assert res2["nuevas"] == 0
    assert res2["duplicados"] == 2


def test_webhook_correo_y_vista_extras(cliente, monkeypatch):
    monkeypatch.setattr(config, "CORREO_WEBHOOK_TOKEN", "secreto-test-123")

    r_unauth = cliente.post("/api/webhook-correo", json={"asunto": "Sin token", "cuerpo": "Queja sin token"})
    assert r_unauth.status_code == 401

    r_ok = cliente.post(
        "/api/webhook-correo",
        headers={"X-Webhook-Token": "secreto-test-123"},
        json={
            "message_id": "<msg-webhook-001@uva.local>",
            "asunto": "Cobro duplicado en tarjeta",
            "cuerpo": "Me han cobrado dos veces la factura del pedido.",
            "fecha": "2026-12-10",
            "producto": "home",
        },
    )
    assert r_ok.status_code == 201
    datos = r_ok.get_json()
    assert datos["duplicado"] is False
    assert datos["tipo_reglas"] == "facturacion"

    # Reenvio idempotente del mismo Message-ID
    r_dup = cliente.post(
        "/api/webhook-correo",
        headers={"Authorization": "Bearer secreto-test-123"},
        json={"message_id": "<msg-webhook-001@uva.local>", "asunto": "Cobro duplicado", "cuerpo": "Repetido"},
    )
    assert r_dup.status_code == 200
    assert r_dup.get_json()["duplicado"] is True

    # Adjunto JPEG en base64
    buf = BytesIO()
    Image.new("RGB", (40, 30), "white").save(buf, "JPEG")
    img_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    r_foto = cliente.post(
        "/api/webhook-correo",
        headers={"X-Webhook-Token": "secreto-test-123"},
        json={
            "message_id": "<msg-webhook-foto-002@uva.local>",
            "asunto": "Foto de hoja de reclamacion",
            "cuerpo": "Adjunto fotografia",
            "adjunto_base64": img_b64,
            "adjunto_nombre": "hoja.jpg",
        },
    )
    assert r_foto.status_code == 201
    assert r_foto.get_json()["formato"] == "foto"

    r_ext = cliente.get("/extras")
    assert r_ext.status_code == 200
    html = r_ext.get_data(as_text=True)
    assert "Identidad Administrada" in html
    assert "func-crm-uva-sog26" in html
    assert "vw_quejas_powerbi" in html


def test_identidad_estado_simulado_y_mi(monkeypatch):
    sim = identidad.estado_autenticacion()
    assert all(item["modo"] == "Simulado" for item in sim)

    monkeypatch.delenv("MODO_SIMULADO", raising=False)
    monkeypatch.setattr(config, "AZURE_USE_MANAGED_IDENTITY", True)
    monkeypatch.setattr(config, "AZURE_STORAGE_ACCOUNT_URL", "https://stcrmuvasog26.blob.core.windows.net")
    monkeypatch.setattr(config, "AZURE_STORAGE_CONTAINER", "quejas-fotos")
    monkeypatch.setattr(config, "VISION_ENDPOINT", "https://vision-crm-uva-sog26.cognitiveservices.azure.com/")
    monkeypatch.setattr(config, "LANGUAGE_ENDPOINT", "https://language-crm-uva-sog26.cognitiveservices.azure.com/")
    monkeypatch.setattr(config, "AZURE_OPENAI_ENDPOINT", "https://oai-crm-uva-sog26.openai.azure.com/")
    monkeypatch.setattr(config, "AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4.1-mini")
    monkeypatch.setattr(config, "AZURE_OPENAI_API_VERSION", "v1")
    monkeypatch.setattr(config, "TRANSLATOR_ENDPOINT", "https://api.cognitive.microsofttranslator.com/")
    monkeypatch.setattr(config, "TRANSLATOR_REGION", "germanywestcentral")
    monkeypatch.setattr(
        config,
        "TRANSLATOR_RESOURCE_ID",
        "/subscriptions/000/resourceGroups/rg/providers/Microsoft.CognitiveServices/accounts/translator",
    )

    estados = {e["servicio"]: e["modo"] for e in identidad.estado_autenticacion()}
    assert estados["Azure Blob Storage"].startswith("Managed Identity")
    assert estados["Azure AI Vision (OCR)"].startswith("Managed Identity")
    assert estados["Azure AI Language"].startswith("Managed Identity")
    assert estados["Azure AI Translator"].startswith("Managed Identity")
    assert estados["Azure OpenAI (gpt-4.1-mini)"].startswith("Managed Identity")
