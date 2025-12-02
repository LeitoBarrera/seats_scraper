from pathlib import Path
from typing import Optional, Dict, Any

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from config.settings import SERVICE_ACCOUNT_FILE, DRIVE_FOLDER_ID

# Alcance mínimo necesario para subir archivos a Drive
SCOPES = ["https://www.googleapis.com/auth/drive.file"]


def get_drive_service():
    """
    Crea y devuelve un cliente de Google Drive usando la cuenta de servicio
    configurada en `SERVICE_ACCOUNT_FILE`.

    Returns:
        Objeto cliente de la API de Google Drive.
    """
    creds = Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE,
        scopes=SCOPES,
    )
    return build("drive", "v3", credentials=creds)


def upload_json_to_drive(
    local_path: Path,
    drive_folder_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Sube un archivo JSON a una carpeta de Google Drive.

    Args:
        local_path: Ruta local al archivo JSON que se desea subir.
        drive_folder_id: ID de la carpeta de Drive donde guardar el archivo.
            Si no se especifica, se utiliza `DRIVE_FOLDER_ID` de settings.

    Returns:
        Diccionario con información del archivo creado en Google Drive,
        incluyendo (siempre que estén disponibles en la respuesta):
        - id
        - name
        - webViewLink
        - webContentLink
    """
    local_path = Path(local_path)

    # Usar carpeta por defecto de configuración si no se pasa una explícita
    if drive_folder_id is None:
        drive_folder_id = DRIVE_FOLDER_ID

    service = get_drive_service()

    # Metadatos básicos del archivo
    file_metadata: Dict[str, Any] = {
        "name": local_path.name,
    }

    if drive_folder_id:
        file_metadata["parents"] = [drive_folder_id]

    media = MediaFileUpload(
        filename=str(local_path),
        mimetype="application/json",
        resumable=False,
    )

    created = (
        service.files()
        .create(
            body=file_metadata,
            media_body=media,
            fields="id, name, webViewLink, webContentLink",
        )
        .execute()
    )

    print(
        f"Subido a Google Drive: {created.get('name')} "
        f"(id={created.get('id')})"
    )
    if created.get("webViewLink"):
        print(f"Enlace de visualización: {created.get('webViewLink')}")

    return created
