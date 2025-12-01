# config/settings.py
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

FROM_DATE = "2025-12-27"  # fecha inicial de la ventana
DATE_WINDOW_DAYS = 1      # días de ventana a partir de FROM_DATE
HEADLESS = False          # True si quieres que Playwright no abra ventana

# Ruta al JSON de la service account (ajústalo al nombre real del archivo)
SERVICE_ACCOUNT_FILE = BASE_DIR / "config" / "keys" / "service_account.json"

# Carpeta de Drive donde subir los JSON (si se habilita)
DRIVE_FOLDER_ID = "1yz2-ClHgslokH7e8jxp-6Dkg07UN2rod"

# Bandera para activar/desactivar subida automática a Google Drive
# En cuentas personales suele dar 403 por tema de cuota de service accounts.
DRIVE_UPLOAD_ENABLED = False
