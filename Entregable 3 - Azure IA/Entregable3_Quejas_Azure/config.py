import os
from pathlib import Path

from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / ".env")

LIMITE_IMAGEN = 20_000_000
LIMITE_PETICION = LIMITE_IMAGEN + 64 * 1024


def usar_simulacion(*valores):
    return os.getenv("MODO_SIMULADO") == "1" or not all(valores)


# ===== Identidad Administrada (Entra ID) y extensiones =====
AZURE_USE_MANAGED_IDENTITY = os.getenv("AZURE_USE_MANAGED_IDENTITY", "0").strip() == "1"
AZURE_STORAGE_ACCOUNT_URL = os.getenv("AZURE_STORAGE_ACCOUNT_URL", "").strip()
TRANSLATOR_RESOURCE_ID = os.getenv("TRANSLATOR_RESOURCE_ID", "").strip()

# ===== Azure SQL Database =====
AZURE_SQL_SERVER = os.getenv("AZURE_SQL_SERVER", "").strip()
AZURE_SQL_DATABASE = os.getenv("AZURE_SQL_DATABASE", "").strip()
AZURE_SQL_USER = os.getenv("AZURE_SQL_USER", "").strip()
AZURE_SQL_PASSWORD = os.getenv("AZURE_SQL_PASSWORD", "").strip()

# ===== Azure Blob Storage =====
AZURE_STORAGE_CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING", "").strip()
AZURE_STORAGE_CONTAINER = os.getenv("AZURE_STORAGE_CONTAINER", "quejas-fotos").strip()

# ===== Azure AI Vision =====
VISION_ENDPOINT = os.getenv("VISION_ENDPOINT", "").strip()
VISION_KEY = os.getenv("VISION_KEY", "").strip()

# ===== Azure AI Translator =====
TRANSLATOR_ENDPOINT = os.getenv("TRANSLATOR_ENDPOINT", "").strip()
TRANSLATOR_KEY = os.getenv("TRANSLATOR_KEY", "").strip()
TRANSLATOR_REGION = os.getenv("TRANSLATOR_REGION", "").strip()

# ===== Azure AI Language =====
LANGUAGE_ENDPOINT = os.getenv("LANGUAGE_ENDPOINT", "").strip()
LANGUAGE_KEY = os.getenv("LANGUAGE_KEY", "").strip()

# ===== Azure OpenAI / Microsoft Foundry =====
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "").strip()
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY", "").strip()
AZURE_OPENAI_DEPLOYMENT_NAME = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "").strip()
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "").strip()

# ===== Ingesta de correo y Azure Function =====
CORREO_WEBHOOK_TOKEN = os.getenv("CORREO_WEBHOOK_TOKEN", "").strip()
IMAP_HOST = os.getenv("IMAP_HOST", "").strip()
IMAP_PORT = int(os.getenv("IMAP_PORT", "993").strip() or "993")
IMAP_USER = os.getenv("IMAP_USER", "").strip()
IMAP_PASSWORD = os.getenv("IMAP_PASSWORD", "").strip()
IMAP_FOLDER = os.getenv("IMAP_FOLDER", "INBOX").strip() or "INBOX"
AZURE_FUNCTION_URL = os.getenv("AZURE_FUNCTION_URL", "").strip()
AZURE_FUNCTION_KEY = os.getenv("AZURE_FUNCTION_KEY", "").strip()
