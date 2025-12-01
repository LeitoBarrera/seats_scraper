from pathlib import Path
from typing import Optional

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from config.settings import SERVICE_ACCOUNT_FILE, DRIVE_FOLDER_ID


SCOPES = ["https://www.googleapis.com/auth/drive.file"]


def get_drive_service():
    """
    Crea un cliente de Google Drive usando la cuenta de servicio.
    """
    creds = Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE,
        scopes=SCOPES,
    )
    service = build("drive", "v3", credentials=creds)
    return service


def upload_json_to_drive(local_path: Path,
                         drive_folder_id: Optional[str] = None):
    """
    Sube un archivo JSON a Google Drive.

    :param local_path: ruta local al archivo JSON
    :param drive_folder_id: ID de la carpeta de Drive (si no se pasa, usa la de settings)
    :return: diccionario con info del archivo creado
    """
    local_path = Path(local_path)
    if drive_folder_id is None:
        drive_folder_id = DRIVE_FOLDER_ID

    service = get_drive_service()

    file_metadata = {
        "name": local_path.name,
    }
    if drive_folder_id:
        file_metadata["parents"] = [drive_folder_id]

    media = MediaFileUpload(
        str(local_path),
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
    print("Enlace de visualización:", created.get("webViewLink"))
    return created
