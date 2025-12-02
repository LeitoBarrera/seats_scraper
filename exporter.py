"""
exporter.py

Responsable de:
- Convertir los objetos Flight a un formato JSON serializable.
- Generar el archivo JSON con metadata + lista de vuelos.
- Subir el archivo a Google Drive (si está habilitado en settings).
"""

from dataclasses import asdict
from datetime import datetime, date
from pathlib import Path
from typing import List, Dict, Any

import json

from config.settings import DRIVE_UPLOAD_ENABLED
from drive_client import upload_json_to_drive
from run_one_search import Flight


def flights_to_serializable(flights: List[Flight]) -> List[Dict[str, Any]]:
    """
    Convierte la lista de objetos Flight a una estructura
    100% serializable por `json.dump`.

    - Convierte dates/datetimes a cadenas ISO-8601.
    - Normaliza las legs.
    - Renombra el campo `flight_class` a `class` para cumplir
      con el esquema solicitado en el enunciado.

    Args:
        flights: Lista de instancias de Flight.

    Returns:
        Lista de diccionarios listos para volcar a JSON.
    """
    serializable: List[Dict[str, Any]] = []

    for f in flights:
        # Conversión básica de dataclass -> dict
        d = asdict(f)

        # Normalizar fecha de salida del vuelo
        if isinstance(f.departure_date, date):
            d["departure_date"] = f.departure_date.isoformat()

        # Normalizar last_updated (datetime -> ISO-8601)
        if f.last_updated is not None:
            d["last_updated"] = f.last_updated.isoformat()

        # Normalizar legs (fechas de cada tramo)
        legs_serializable: List[Dict[str, Any]] = []
        for leg in f.legs:
            leg_dict = asdict(leg)
            if leg.leg_departure_datetime is not None:
                leg_dict["leg_departure_datetime"] = (
                    leg.leg_departure_datetime.isoformat()
                )
            if leg.leg_arrival_datetime is not None:
                leg_dict["leg_arrival_datetime"] = (
                    leg.leg_arrival_datetime.isoformat()
                )
            legs_serializable.append(leg_dict)

        d["legs"] = legs_serializable

        # Renombrar `flight_class` -> `class` (campo requerido por el enunciado)
        if "flight_class" in d:
            d["class"] = d.pop("flight_class")
        else:
            # Si por alguna razón no existe, se deja explícitamente en None
            d["class"] = None

        serializable.append(d)

    return serializable


def save_flights_json(
    flights: List[Flight],
    output_dir: Path,
    routes: List[Dict[str, str]],
    from_date: date,
    to_date: date,
) -> Path:
    """
    Genera un archivo JSON con:

    - metadata: info de la ejecución (rango de fechas, routes, timestamp, etc.).
    - flights: lista de vuelos normalizados.

    Si `DRIVE_UPLOAD_ENABLED` es True, intenta subir el archivo
    a Google Drive usando `upload_json_to_drive`.

    Args:
        flights: Lista de vuelos recopilados por el scraper.
        output_dir: Carpeta local donde se guardará el JSON.
        routes: Lista de rutas usadas en la ejecución (origen/destino).
        from_date: Fecha inicial de la ventana de scraping.
        to_date: Fecha final de la ventana de scraping.

    Returns:
        Ruta local al archivo JSON generado.
    """
    # Asegurarnos de que la carpeta de salida existe
    output_dir.mkdir(parents=True, exist_ok=True)

    # Nombre de archivo con convención:
    # seats_<from_date>_<to_date>_<timestamp>.json
    now_str = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"seats_{from_date.isoformat()}_{to_date.isoformat()}_{now_str}.json"
    path = output_dir / filename

    payload: Dict[str, Any] = {
        "metadata": {
            "generated_at_utc": datetime.utcnow().isoformat() + "Z",
            "from_date": from_date.isoformat(),
            "to_date": to_date.isoformat(),
            "num_flights": len(flights),
            "routes": routes,
        },
        "flights": flights_to_serializable(flights),
    }

    # Guardar el archivo en disco
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"\nArchivo JSON guardado en: {path}")

    # Subir a Google Drive si está configurado
    if DRIVE_UPLOAD_ENABLED:
        try:
            upload_json_to_drive(path)
        except Exception as e:
            # No queremos romper toda la ejecución solo porque falle la subida
            print(f"[WARN] No se pudo subir el archivo a Drive: {e}")

    return path
