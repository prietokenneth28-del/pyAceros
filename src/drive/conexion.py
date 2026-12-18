"""Conexión con Google Drive (OAuth de usuario, solo lectura).

Lee la configuración del archivo .env del proyecto:
    DRIVE_MODO                -> "oauth"
    DRIVE_CARPETA_RAIZ_ID     -> ID de la carpeta desde la que se navega
    DRIVE_CLIENT_SECRET_FILE  -> ruta al client_secret.json (opcional)
    DRIVE_TOKEN_FILE          -> dónde guardar el token tras autorizar
    GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET -> se usan si no existe el client_secret.json
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ_PROYECTO / ".env")

SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]


def _ruta(variable: str, por_defecto: str) -> Path:
    """Resuelve rutas del .env relativas a la raíz del proyecto."""
    ruta = Path(os.getenv(variable, por_defecto))
    return ruta if ruta.is_absolute() else RAIZ_PROYECTO / ruta


def _crear_flujo() -> InstalledAppFlow:
    secret_file = _ruta("DRIVE_CLIENT_SECRET_FILE", "credenciales/client_secret.json")
    if secret_file.exists():
        return InstalledAppFlow.from_client_secrets_file(str(secret_file), SCOPES)

    client_id = os.getenv("GOOGLE_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
    if not (client_id and client_secret):
        raise RuntimeError(
            f"No se encontró {secret_file} ni GOOGLE_CLIENT_ID/GOOGLE_CLIENT_SECRET en el .env"
        )
    config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost"],
        }
    }
    return InstalledAppFlow.from_client_config(config, SCOPES)


def obtener_credenciales() -> Credentials:
    token_file = _ruta("DRIVE_TOKEN_FILE", "credenciales/token_drive.json")
    creds = None
    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except Exception:
            creds = None  # token revocado: se vuelve a autorizar

    if not creds or not creds.valid:
        print("Abriendo el navegador para autorizar el acceso a Google Drive...")
        # Puerto fijo: debe coincidir con la URI registrada en Google Cloud
        # (http://localhost:8090/) si el cliente OAuth es de tipo "Aplicación web".
        puerto = int(os.getenv("DRIVE_OAUTH_PUERTO", "8090"))
        creds = _crear_flujo().run_local_server(port=puerto, prompt="consent")

    token_file.parent.mkdir(parents=True, exist_ok=True)
    token_file.write_text(creds.to_json(), encoding="utf-8")
    return creds


def obtener_servicio():
    """Devuelve el cliente de la API de Drive v3."""
    modo = os.getenv("DRIVE_MODO", "oauth").lower()
    if modo != "oauth":
        raise RuntimeError(f"DRIVE_MODO='{modo}' no soportado (use 'oauth').")
    return build("drive", "v3", credentials=obtener_credenciales(), cache_discovery=False)


def carpeta_raiz_id() -> str:
    return os.getenv("DRIVE_CARPETA_RAIZ_ID") or "root"
