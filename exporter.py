# exporter.py
from dataclasses import asdict
from datetime import datetime, date
from pathlib import Path
from typing import List, Dict, Any

import json

from config.settings import DRIVE_UPLOAD_ENABLED
from drive_client import upload_json_to_drive
from run_one_search import Flight  # ajusta import si tu modelo está en otro archivo


def flights_to_serializable(flights: List[Flight]) -> List[Dict[str, Any]]:
    """
    Convierte la lista de Flight (con datetimes, dates, etc.)
    a algo serializable por json (strings ISO-8601).
    """
    serializable = []

    for f in flights:
        d = asdict(f)

        # normalizar fecha del vuelo
        if isinstance(f.departure_date, date):
            d["departure_date"] = f.departure_date.isoformat()

        # normalizar last_updated
        if f.last_updated is not None:
            d["last_updated"] = f.last_updated.isoformat()

        # normalizar legs
        legs_serializable = []
        for leg in f.legs:
            leg_dict = asdict(leg)
            if leg.leg_departure_datetime is not None:
                leg_dict["leg_departure_datetime"] = leg.leg_departure_datetime.isoformat()
            if leg.leg_arrival_datetime is not None:
                leg_dict["leg_arrival_datetime"] = leg.leg_arrival_datetime.isoformat()
            legs_serializable.append(leg_dict)

        d["legs"] = legs_serializable

        # 🔁 Renombrar 'flight_class' -> 'class' para cumplir el esquema del enunciado
        if "flight_class" in d:
            d["class"] = d.pop("flight_class")
        else:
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
    Guarda un JSON con metadata + flights y, si está activado,
    lo sube a Google Drive.
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    now = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"seats_{from_date.isoformat()}_{to_date.isoformat()}_{now}.json"
    path = output_dir / filename

    payload = {
        "metadata": {
            "generated_at_utc": datetime.utcnow().isoformat() + "Z",
            "from_date": from_date.isoformat(),
            "to_date": to_date.isoformat(),
            "num_flights": len(flights),
            "routes": routes,
        },
        "flights": flights_to_serializable(flights),
    }

    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"\nArchivo JSON guardado en: {path}")

    # 🚀 Subir a Google Drive si está activado
    if DRIVE_UPLOAD_ENABLED:
        try:
            upload_json_to_drive(path)
        except Exception as e:
            print(f"[WARN] No se pudo subir el archivo a Drive: {e}")

    return path
