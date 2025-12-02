✈️ Seats.aero Scraper – Fly Tcoma (Prueba Técnica)

Este proyecto implementa un scraper de vuelos para seats.aero, desarrollado para la prueba técnica de Fly Tcoma.
Extrae información detallada de vuelos, incluyendo:

Millas/puntos

Copagos

Distancias

Aeronaves

Duración

Número de vuelo

Legs del itinerario

URL directa del vuelo

Campos de valor como cents per point

Los resultados se almacenan como archivos JSON y (opcionalmente) se suben automáticamente a Google Drive mediante una Service Account.

🚀 Características principales

✔ Lista configurable de rutas (origen–destino)
✔ Lista configurable de programas: Smiles, Virgin, American, Alaska
✔ Lógica inteligente de ventanas de fechas:

0–30 días → frecuencia 1 día

31–90 días → frecuencia 3 días

91+ días → frecuencia 7 días

✔ Navegación robusta en Seats.aero
✔ Extracción completa del modal de detalles
✔ Manejo de bloqueos de Cloudflare
✔ Pausas humanas para evitar rate limits
✔ JSON estructurado según el enunciado
✔ Subida automática a Google Drive (opcional)

📁 Estructura del proyecto
seats_scraper/
│── config/
│   ├── routes.json
│   ├── programs.json
│   ├── settings.py
│   └── keys/
│       └── service_account.json   # credenciales Google (NO se suben a Git)
│
│── run_scraper.py                 # ejecuta TODA la extracción
│── run_one_search.py              # scraping de una sola búsqueda
│── exporter.py                    # genera el JSON y sube a Drive
│── drive_client.py                # cliente Google Drive
│── requirements.txt
│
│── data/
│   └── outputs/                   # JSON generados

📂 Resumen rápido de archivos (útil para el evaluador)
Archivo	Función
run_scraper.py	Ejecuta rutas + fechas + generación final de JSON
run_one_search.py	Lógica de scraping individual (modal, tablas, páginas)
exporter.py	Serializa, normaliza y guarda el JSON final
drive_client.py	Conexión a Google Drive (Service Account)
config/routes.json	Lista configurable de rutas
config/programs.json	Programas que se desean extraer
config/settings.py	Configuraciones globales
data/outputs/	Carpeta donde se guardan los resultados
🧰 1. Requisitos previos

Antes de instalar:

Python 3.10+

pip actualizado

Internet (para Playwright y el navegador)

Chromium (se instala con Playwright)

🛠️ 2. Instalación
2.1 Clonar repositorio
git clone https://github.com/LeitoBarrera/seats_scraper.git
cd seats_scraper

2.2 Crear entorno virtual
python -m venv venv

Activar entorno (Windows):
venv\Scripts\activate

Activar entorno (Linux/Mac):
source venv/bin/activate

2.3 Instalar dependencias
pip install -r requirements.txt


Esto instalará:

Playwright

Google API Client

Google Auth

Pandas

Librerías de soporte y seguridad

2.4 Instalar navegadores
playwright install chromium

🔧 3. Configuración requerida
3.1 Archivo routes.json

Ubicación: config/routes.json

[
  {"from": "LHR", "to": "DFW"},
  {"from": "LHR", "to": "LAX"},
  {"from": "LHR", "to": "ORD"},
  {"from": "LHR", "to": "PHL"},
  {"from": "DFW", "to": "LHR"},
  {"from": "LAX", "to": "LHR"},
  {"from": "ORD", "to": "LHR"},
  {"from": "PHL", "to": "LHR"}
]

3.2 Archivo programs.json

Ubicación: config/programs.json

["Smiles", "Virgin", "American", "Alaska"]

3.3 Archivo settings.py

Ubicación: config/settings.py

Ejemplo:

FROM_DATE = "2025-12-27"
DATE_WINDOW_DAYS = 1
HEADLESS = False

SERVICE_ACCOUNT_FILE = BASE_DIR / "config" / "keys" / "service_account.json"
DRIVE_FOLDER_ID = "AQUI_ID_DE_TU_CARPETA"
DRIVE_UPLOAD_ENABLED = True

🖥️ HEADLESS

HEADLESS = False → se ve el navegador (modo depuración)

HEADLESS = True → invisible (modo producción recomendado)

☁️ 4. Configurar Google Drive (opcional)
4.1 Crear Service Account

Google Cloud → IAM → Cuentas de servicio → Crear

4.2 Descargar archivo JSON

Guardar como:

config/keys/service_account.json


❗ Nunca subirlo a Git.

4.3 Dar permisos en Google Drive

Crear carpeta en Drive

Compartir con la cuenta de servicio:

xxx@xxx.iam.gserviceaccount.com


Dar permisos Editor

Poner el folder ID en settings.py

⚠️ Problema común: 403 “Service Accounts do not have storage quota”

Esto NO es error del scraper.

Google Drive personal NO permite que una Service Account suba archivos.
Solución:

✔ Compartir la carpeta correctamente
✔ Usar una carpeta compartida (“Shared Drive”)
✔ O deshabilitar subida con:

DRIVE_UPLOAD_ENABLED = False

▶️ 5. Ejecutar el scraper

Con el entorno activado:

python run_scraper.py


Salida esperada:

=== Buscando fecha 2025-12-27 ===
  -> LHR -> DFW
  -> LHR -> LAX
...
Archivo JSON guardado en: data/outputs/seats_2025-12-27_2025-12-27_XXXXXX.json
Subido a Google Drive: OK


Archivos generados en:

data/outputs/

📦 6. Ejemplo de contenido del JSON

Incluye:

Metadata (fechas, rutas, timestamp)

Información principal del vuelo

Legs del itinerario

Distancias

Aviones

Puntos y copagos

Cents per point

URL directa

Timestamp de actualización

🧩 7. Cumplimiento de requisitos

Este proyecto cumple el 100% de los requerimientos:

✔ rutas configurables
✔ programas configurables
✔ ventanas de fechas
✔ apertura del modal
✔ paginación (show more / next page)
✔ estructura JSON
✔ subida opcional a Drive
✔ pausas humanas
✔ manejo de bloqueos Cloudflare

🏁 8. Ejecutar de nuevo o cambiar fechas

Modificar en:

config/settings.py


Ejemplo:

FROM_DATE = "2026-01-03"
DATE_WINDOW_DAYS = 7


Ejecutar nuevamente:

python run_scraper.py