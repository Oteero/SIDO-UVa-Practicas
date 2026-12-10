# Entregable 3 — CRM Analítico de Quejas en Azure (`SIDO · UVa 2026–2027`)

Aplicación en Python + Flask que carga quejas multilingües (texto directo y fotografías manuscritas/impresas), las almacena en **Azure Blob Storage** y **Azure SQL Database**, las procesa por lotes con **Azure AI Vision (OCR)**, **Azure AI Translator**, **Azure AI Language** (sentimiento y frases clave en lotes) y un doble clasificador (**Reglas en Python + Azure OpenAI `gpt-4.1-mini`**), evaluando objetivamente su calidad y exponiendo un cuadro de mando web con **Chart.js** en **Azure App Service**.

---

## Estructura del proyecto

```text
Entregable3_Quejas_Azure/
├── app.py                     # Cuadro de mando Flask, filtros, fichas, CSV, /evaluacion, /nueva, /extras y webhook
├── cargar_dataset.py          # Sube fotos a Blob Storage e inserta quejas/evaluación en Azure SQL
├── procesar.py                # Proceso por lotes idempotente (procesada = 0) con retry 429
├── importar_correos.py        # Ingesta automática desde buzón IMAP SSL o archivos .eml
├── config.py                  # Lectura de variables de entorno, Managed Identity y .env
├── requirements.txt           # Dependencias Python (Flask, azure-identity, pymssql, SDKs Azure, openai, gunicorn)
├── startup.sh                 # Comando de arranque Linux en Azure App Service
├── .env.example               # Plantilla de variables sin secretos
├── sql/schema.sql             # Esquema T-SQL (tablas + vista dbo.vw_quejas_powerbi)
├── servicios/
│   ├── identidad.py           # DefaultAzureCredential (Entra ID RBAC) sin claves en Azure
│   ├── db.py                  # Conexión pymssql (reintento auto-pause) + consultas y vista Power BI
│   ├── storage.py             # Contenedor privado Blob Storage (quejas-fotos) con Managed Identity / key
│   ├── vision.py              # OCR Image Analysis 4.0 Read + pausa/reintento F0
│   ├── traductor.py           # Detección de idioma y traducción al español (Entra ID o key)
│   ├── language.py            # Análisis por lotes (10 docs) y reglas de clasificación
│   ├── clasificador_ia.py     # Clasificador Azure OpenAI Responses API v1 (comparativa)
│   ├── correo.py              # Parser RFC-5322 (.eml / IMAP), anonimización PII e idempotencia
│   └── errores.py             # Gestión de excepciones y backoff exponencial ante HTTP 429
├── azure_function/            # Azure Function v2 (Timer cada 30 min + HTTP trigger procesar-lote)
├── powerbi/                   # Cuadro de mando Power BI (PDF exportado, consulta M, medidas DAX y tema UVa)
├── integraciones/             # Plantilla Logic Apps / Power Automate para el webhook de correo
├── scripts/
│   ├── preparar_dataset.py    # Selección anonimizada Olist (150 quejas, 4 idiomas, 25 fotos OCR)
│   └── evaluar_calidad.py     # Accuracy, matrices de confusión Reglas vs IA y WER OCR
├── datos/                     # Dataset de 150 quejas, 25 fotos JPEG, OCR simulado, muestras .eml y JSON
├── memoria_latex/             # Memoria técnica en LaTeX y PDF (memoria_entregable3.pdf, 7 páginas)
├── templates/ & static/       # Interfaz web responsiva + gráficos Chart.js + vista /extras
└── tests/                     # Tests unitarios (pytest con MODO_SIMULADO=1)
```

---

## Puesta en marcha local

1. **Entorno virtual y dependencias** (Python 3.12 / 3.13):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. **Configuración de credenciales**:
   Copia `.env.example` a `.env` y completa las claves y cadenas de conexión de Azure SQL, Blob Storage, Vision, Translator, Language y (opcionalmente) Azure OpenAI. **Nunca subas `.env` al repositorio.**
3. **Preparación, carga y procesamiento por lotes**:
   ```powershell
   python scripts\preparar_dataset.py
   python cargar_dataset.py
   python procesar.py
   python scripts\evaluar_calidad.py
   ```
4. **Ejecución local del cuadro de mando y tests**:
   ```powershell
   $env:MODO_SIMULADO = "1"; pytest -q
   flask --app app run --debug
   ```

---

## Resultados verificados en producción

- **Web App pública:** https://app-crm-uva-sog26.azurewebsites.net/ (incluye `/evaluacion`, `/nueva`, `/extras` y `POST /api/webhook-correo`)
- **Azure Function por lotes:** `func-crm-uva-sog26` (Timer `0 */30 * * * *` + HTTP trigger `/api/procesar-lote`)
- **Identidad Administrada (Entra ID / RBAC):** activa en `app-crm-uva-sog26` y `func-crm-uva-sog26` para **Blob Storage, AI Vision, AI Translator, AI Language y Azure OpenAI** (sin claves ni cadena de conexión en App Settings).
- **Vista analítica Power BI:** `dbo.vw_quejas_powerbi` (`150` filas, `31` columnas), informe exportado en [`powerbi/Entregable3_PowerBI_AzureSQL.pdf`](powerbi/Entregable3_PowerBI_AzureSQL.pdf) y artefactos M/DAX/tema.
- **Procesamiento por lotes (`procesar.py`):** `150/150` quejas procesadas (`0` errores, `15.010` tokens en Azure OpenAI `gpt-4.1-mini`).
- **Evaluación de calidad (`scripts/evaluar_calidad.py`):**
  - Reglas en Python: **`76,0 %`** (`38/50`, `0,07 ms/queja`).
  - Azure OpenAI `gpt-4.1-mini` (zero-shot): **`54,0 %`** (`27/50`, `1630,27 ms/queja`).
  - OCR Azure AI Vision (10 fotos): **`99,63 %`** exactitud a nivel de palabra (`WER 0,37 %`).
- **Tests unitarios (`MODO_SIMULADO=1`):** **`9 passed`**.

---

## Despliegue en Azure App Service y Function App (Linux `PYTHON:3.12`)

1. Configurar las variables en App Service con `AZURE_USE_MANAGED_IDENTITY=1`, `AZURE_STORAGE_ACCOUNT_URL`, endpoints de subdominio propio (`vision`, `language`, `oai`), `TRANSLATOR_RESOURCE_ID`, credenciales SQL, `AZURE_FUNCTION_URL`/`AZURE_FUNCTION_KEY` y `CORREO_WEBHOOK_TOKEN`.
2. Configurar comando de arranque `bash startup.sh`.
3. Desplegar el paquete web mediante `az webapp deploy --type zip` y la función en `azure_function/` mediante `az functionapp deployment source config-zip --build-remote true`.
