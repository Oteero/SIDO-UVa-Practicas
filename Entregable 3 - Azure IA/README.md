# Entregable 3 — Servicios de IA y Cloud en Microsoft Azure

![Azure](https://img.shields.io/badge/Microsoft%20Azure-App%20Service%20%26%20SQL-0078D4?style=flat-square&logo=microsoftazure&logoColor=white)
![Azure AI](https://img.shields.io/badge/Azure%20AI-Vision%20%7C%20Translator%20%7C%20Language-50E6FF?style=flat-square&logo=microsoftazure&logoColor=black)
![Azure OpenAI](https://img.shields.io/badge/Azure%20OpenAI-gpt--4.1--mini-412991?style=flat-square)
![Python](https://img.shields.io/badge/Python%203.12-Flask%20%26%20Chart.js-3776AB?style=flat-square&logo=python&logoColor=white)

Tercera práctica de la asignatura, centrada en el diseño, desarrollo y despliegue en producción sobre **Azure for Students** de una aplicación analítica de gestión de quejas multilingües impulsada por servicios cognitivos e IA generativa.

> [!TIP]
> **Web App desplegada en producción:** [https://app-crm-uva-sog26.azurewebsites.net/](https://app-crm-uva-sog26.azurewebsites.net/)

---

## 1. Proyecto principal — CRM Analítico de Quejas (`Entregable3_Quejas_Azure/`)

### Arquitectura y flujo de procesamiento

```mermaid
flowchart TB
    DS["Dataset Olist anonimizado<br/>150 quejas · 4 idiomas (pt, en, fr, es)<br/>125 texto + 25 fotos JPEG"] --> LOAD["cargar_dataset.py"]
    LOAD --> BLOB["Azure Blob Storage<br/>Contenedor privado quejas-fotos"]
    LOAD --> SQL["Azure SQL Database<br/>tipos · quejas · analisis · evaluacion"]

    SQL --> BATCH["procesar.py (lote idempotente)"]
    BLOB --> OCR["Azure AI Vision<br/>OCR Image Analysis 4.0"]
    OCR --> BATCH
    BATCH --> TR["Azure AI Translator<br/>Detección idioma + Traducción ES"]
    TR --> LANG["Azure AI Language<br/>Sentimiento + Frases clave (lotes de 10)"]
    LANG --> CLS["Doble clasificación<br/>Reglas Python vs. gpt-4.1-mini"]
    CLS --> SQL

    SQL --> WEB["Flask + Chart.js (app.py)<br/>Azure App Service Linux (F1)"]
    BLOB --> WEB
```

### Qué se ha implementado

- **Preparación del dataset (`scripts/preparar_dataset.py`):** selección de **150 quejas reales anonimizadas** de Olist repartidas en **4 idiomas** (`pt`: 50, `en`: 45, `fr`: 30, `es`: 25): **125 en texto directo** y **25 fotografías JPEG** generadas bajo 6 condiciones OCR (limpia, cuadriculada, arrugada con sombra, luz baja, cursiva difícil y desenfoque), más **50 etiquetas manuales** y **10 transcripciones** para evaluación objetiva.
- **Persistencia en Azure:**
  - **Azure SQL Database** (`sql/schema.sql`, conector `pymssql`) con esquema normalizado (`tipos`, `quejas`, `analisis`, `evaluacion`).
  - **Azure Blob Storage** en contenedor privado `quejas-fotos` servido a través de la propia aplicación (`/foto/<blob>`).
- **Pipeline por lotes (`procesar.py`):** ejecución idempotente (`procesada = 0`) con reintentos ante límites HTTP 429 (`Free F0`). Procesadas las `150/150` quejas sin errores (`15.010` tokens totales en Azure OpenAI).
- **Cuadro de mando web (`app.py`, `Chart.js`):**
  - KPIs globales (`150` quejas, `4` idiomas, `80,0 %` negativas) y 6 gráficos interactivos (distribución por tipo, idioma, formato, sentimiento por tipo y evolución mensual).
  - Top frases clave, filtros dinámicos y exportación `/exportar.csv`.
  - Ficha individual `/queja/<id>` con visor privado de imagen, pestaña `/evaluacion`, formulario `/nueva` para alta en vivo y panel `/extras`.
- **Extensiones avanzadas (8/8 extras implementados y desplegados):**
  - **Identidad Administrada (Entra ID / RBAC):** `servicios/identidad.py` con `DefaultAzureCredential` y subdominios propios; 5 de 6 servicios (`Blob Storage`, `AI Vision`, `AI Translator`, `AI Language`, `Azure OpenAI`) operan sin claves en producción.
  - **Azure Function por lotes (`func-crm-uva-sog26`):** `azure_function/function_app.py` (Timer cada 30 min + HTTP trigger `/api/procesar-lote`) desplegada en Consumption Linux.
  - **Ingesta automática de correo electrónico:** `importar_correos.py` (IMAP SSL y `.eml` en `datos/correos_eml/`) + webhook protegido `POST /api/webhook-correo` y plantilla Logic Apps (`integraciones/`).
  - **Power BI sobre Azure SQL:** vista consolidada `dbo.vw_quejas_powerbi` (`150` filas, `31` columnas) y cuadro de mando en `powerbi/` ([PDF exportado](Entregable3_Quejas_Azure/powerbi/Entregable3_PowerBI_AzureSQL.pdf), consulta M, medidas DAX y tema UVa).
- **Memoria técnica:** [`Entregable3_Quejas_Azure/memoria_latex/memoria_entregable3.pdf`](Entregable3_Quejas_Azure/memoria_latex/memoria_entregable3.pdf) (7 páginas en LaTeX).

### Resultados de evaluación de calidad (`scripts/evaluar_calidad.py`)

| Componente evaluado | Muestra | Métrica principal | Tiempo medio / detalle |
| :--- | :---: | :---: | :--- |
| **Clasificador por reglas (Python)** | 50 quejas | **`76,0 %`** (`38/50`) | `0,07 ms / queja` · determinista y coste cero |
| **Azure OpenAI `gpt-4.1-mini` (zero-shot)** | 50 quejas | **`54,0 %`** (`27/50`) | `1630,27 ms / queja` · sin ejemplos *few-shot* |
| **Azure AI Vision OCR (Read 4.0)** | 10 fotos | **`99,63 %`** exactitud palabra | `1/273` errores (`WER 0,37 %`) |

<details>
<summary>Ver ejemplos de fotografías de prueba OCR (luz baja y cursiva difícil)</summary>

| Condición: luz baja (`pt`) | Condición: cursiva difícil (`pt`) |
| :---: | :---: |
| ![Luz baja](Entregable3_Quejas_Azure/memoria_latex/figuras/queja_004_pt_luz_baja.jpg) | ![Cursiva difícil](Entregable3_Quejas_Azure/memoria_latex/figuras/queja_005_pt_cursiva_dificil.jpg) |

</details>

Para la guía detallada de despliegue y archivos de este proyecto, consulta [`Entregable3_Quejas_Azure/README.md`](Entregable3_Quejas_Azure/README.md).

---

## 2. Taller guiado de clase (`crm-azure-alumnos/paso6_respuesta_ia/`)

Versión final del taller práctico de atención al cliente con notas manuscritas en Flask + Azure AI, incorporando las ampliaciones propuestas:

1. **Nueva categoría `baja`:** reglas prioritarias frente a quejas/consultas en `servicios/language.py`, respuestas en 5 idiomas y muestra sintética `baja_es.jpg`.
2. **Expediente completo en JSON:** persistencia automática de `<uuid>.json` junto a cada fotografía `<uuid>.jpg` en Blob Storage (o `uploads_simulado/` en modo local). Ejemplo real en [`evidencias/ejemplo_expediente.json`](evidencias/ejemplo_expediente.json).
3. **Comparativa de prompts (`gpt-4.1-mini`):** contraste entre el prompt profesional y la variante informal en [`evidencias/comparar_prompts.py`](evidencias/comparar_prompts.py) y [`evidencias/comparativa_prompts.md`](evidencias/comparativa_prompts.md).
4. **Panel `/historial` y descarga `/expediente/<nombre_json>`:** KPIs en vivo, barras de distribución, filtro por categoría (`?tipo=`) y descarga validada de expedientes JSON.

---

## 3. Ejecución local y tests (sin claves de Azure)

Ambos proyectos disponen de modo simulado (`MODO_SIMULADO=1`) para ejecutar la aplicación y los tests unitarios en local:

```powershell
# 1. Tests del CRM Analítico de Quejas (Entregable 3)
cd Entregable3_Quejas_Azure
$env:MODO_SIMULADO = "1"; pytest -q

# 2. Tests del taller guiado (paso 6)
cd ..\crm-azure-alumnos\paso6_respuesta_ia
$env:MODO_SIMULADO = "1"; pytest -q
```

> [!NOTE]
> Para ejecutar contra recursos reales de Azure, copia `.env.example` a `.env` en el proyecto correspondiente y rellena tus claves y cadenas de conexión. Ningún archivo `.env` se sube al repositorio.
