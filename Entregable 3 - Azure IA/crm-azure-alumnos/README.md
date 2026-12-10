# Notas de clientes con IA en Azure · Material del alumno

Cloud en los Sistemas de Información · 4.º Ingeniería Informática · Universidad de Valladolid · Curso 2026-2027

Vamos a construir, paso a paso, una web de atención al cliente: subes la foto de una nota manuscrita y la app la guarda, lee el texto, lo traduce, analiza el sentimiento, decide si es una queja, sugerencia, felicitación o consulta, y redacta con IA un borrador de respuesta en el idioma del cliente.

## Qué hay en esta carpeta

| Carpeta | Qué es |
|---|---|
| `paso0_flask_base` … `paso6_respuesta_ia` | Una app completa por paso. Cada una incluye todo lo anterior más lo nuevo. **Abre en VS Code la del paso en que estemos.** |
| `muestras/` | 8 fotos de notas manuscritas para probar (con su texto en `.txt`). |
| `despliegue/` | Copias limpias de los pasos 4, 5 y 6, listas para publicar en Azure (sin `.env`, sin tests). **Despliega siempre desde aquí.** |
| `variables_azure/` | Plantillas de variables para la Web App y un script que las genera desde tu `.env`. |
| `CAMBIOS.md` | Qué ficheros cambian en cada paso. |
| `requirements.txt` | Todas las librerías de todos los pasos, para crear un único entorno. |

En el código, lo importante de cada paso está marcado con comentarios como `# ===== PARTE 1.2 · … =====`.

## Antes de clase

1. Activa **Azure for Students** con tu correo de la UVa y comprueba que entras en https://portal.azure.com
2. Instala **Python 3.12**, **VS Code** y, en VS Code, las extensiones **Python** y **Azure App Service**.
3. Descomprime esta carpeta y prepara el entorno **una sola vez**, desde `crm-azure-alumnos`:

macOS / Linux:
```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows (PowerShell):
```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Comprueba que funciona: `cd paso0_flask_base` y `python -m pytest -q` (debe decir `13 passed`).

## En cada paso

1. Abre la carpeta del paso en VS Code (**File → Open Folder**) y una terminal. Activa el entorno: `source ../.venv/bin/activate` (Windows: `..\.venv\Scripts\Activate.ps1`).
2. Crea el `.env` del paso **copiando el del paso anterior** (así conservas tus claves):
   `cp ../paso1_blob/.env .env` (en el paso 0 y el 1: `cp .env.example .env`).
3. Crea en el portal el recurso de ese paso y añade sus variables al `.env` (mira `.env.example`: cada variable dice de dónde se copia).
4. Arranca la app: `python -m flask --app app run` y abre http://127.0.0.1:5000
5. Sube la foto de `muestras/` que indique el profesor y comprueba el resultado.

> **Ojo:** el `.env` tiene que estar **en la carpeta del paso que arrancas**. Si ves «Modo simulado: sin conexión a …», falta alguna variable en ese `.env` o no has reiniciado Flask (`Ctrl + C` y arrancar otra vez).

| Paso | Recurso en Azure (grupo `rg-crm-uva`, West Europe) | Variables nuevas |
|---|---|---|
| 0 · Flask | Ninguno | `MODO_SIMULADO` |
| 1 · Blob | Cuenta de almacenamiento (Estándar, LRS) + contenedor privado `notas-manuscritas` | `AZURE_STORAGE_CONNECTION_STRING`, `AZURE_STORAGE_CONTAINER` |
| 2 · OCR | Computer Vision, plan **Free F0** | `VISION_ENDPOINT`, `VISION_KEY` |
| 3 · Traducción | Translator, plan **Free F0** | `TRANSLATOR_ENDPOINT`, `TRANSLATOR_KEY`, `TRANSLATOR_REGION` (= `westeurope`) |
| 4 · Publicar | App Service (Linux, Python 3.12, plan **Free F1**) | Las de arriba, en la Web App |
| 5 · Análisis | Language service, plan **Free F0** | `LANGUAGE_ENDPOINT`, `LANGUAGE_KEY` |
| 6 · Respuesta IA | Azure OpenAI (S0) + despliegue del modelo `gpt-5.4-mini` en Foundry | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT_NAME`, `AZURE_OPENAI_API_VERSION` (= `v1`) |

## Publicar en Azure (pasos 4, 5 y 6)

1. **Crea la Web App**: App Services → Crear → Aplicación web · Código · **Python 3.12** · Linux · West Europe · plan **Free F1**.
2. **Comando de inicio**: en la Web App, Configuración → Configuración general → Comando de inicio: `bash startup.sh` → Guardar.
3. **Variables**: genera el JSON con tus claves desde la carpeta `crm-azure-alumnos`:
   ```bash
   python variables_azure/env_a_appsettings.py paso4_publicar/.env
   ```
   Abre `variables_azure/mis_appsettings.json`, copia todo y pégalo en la Web App: Configuración → Variables de entorno → Configuración de la aplicación → **Edición avanzada** (sustituye todo el contenido) → Aceptar → **Aplicar**.
   Si prefieres escribirlas a mano, tienes las plantillas sin valores en `variables_azure/appsettings_pasoN.json`.
4. **Despliega**: en VS Code abre la carpeta `despliegue/paso4_publicar` (o la del paso 5 o 6), pulsa `Cmd/Ctrl + Shift + P` → **Azure App Service: Deploy to Web App…** → elige tu Web App → Deploy.
5. **Espera** a que termine la compilación (3-5 minutos; míralo en **Output** de VS Code o en el portal, Centro de implementación → Registros). Si abres la web antes verás **503**: es normal, espera y recarga.

> **Nunca despliegues la carpeta `pasoN_…` directamente**: lleva tu `.env` con las claves. Usa siempre `despliegue/`.
> Si cambias `prompt_respuesta.txt`, cámbialo también en `despliegue/paso6_respuesta_ia/` antes de desplegar.

## Al terminar: borra todo

Portal → Grupos de recursos → `rg-crm-uva` → **Eliminar grupo de recursos**. Lo que no borras, consume crédito.
Borra también `variables_azure/mis_appsettings.json`.

## Errores típicos

| Síntoma | Causa |
|---|---|
| «Modo simulado: sin conexión a …» | Falta una variable en el `.env` **de esa carpeta**, o no has reiniciado Flask |
| 401 | Clave mal copiada o de otro recurso; en Translator, región mal puesta (`westeurope`, no «West Europe») |
| Cadena de conexión no válida | Has copiado la clave de Storage en vez de la **cadena de conexión** |
| ContainerNotFound | El contenedor no se llama exactamente `notas-manuscritas` |
| 429 | Has superado el límite del plan gratuito; espera un minuto |
| «usa el endpoint base HTTPS del recurso» | En `AZURE_OPENAI_ENDPOINT` sobra lo que va detrás de `.com/` |
| DeploymentNotFound | `AZURE_OPENAI_DEPLOYMENT_NAME` no es el nombre de tu despliegue en Foundry |
| 503 en la web publicada | La compilación no ha terminado o la app se está reiniciando; espera 2-5 minutos |
| Puerto 5000 ocupado (Mac) | `python -m flask --app app run --port 5001` |
