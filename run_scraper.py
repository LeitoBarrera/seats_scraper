"""
run_scraper.py

Script orquestador del scraper de seats.aero para Fly Tcoma.

Responsabilidades:
- Cargar rutas origen–destino desde config/routes.json.
- Generar una ventana de fechas con diferente frecuencia según lejanía:
    * 0–30 días    -> cada 1 día
    * 31–90 días   -> cada 3 días
    * > 90 días    -> cada 7 días
- Ejecutar el scraping para cada (ruta, fecha) usando scrape_one_flight.
- Acumular todos los vuelos en memoria.
- Guardar un único JSON con:
    * metadata (rango de fechas, rutas, num_flights, timestamp)
    * lista de flights serializados
- (Opcional) Subir el JSON a Google Drive vía exporter.save_flights_json.
"""

from datetime import datetime, timedelta, date
from pathlib import Path
from typing import List, Dict, Any

import json

from config.settings import FROM_DATE, DATE_WINDOW_DAYS
from run_one_search import scrape_one_flight, human_pause
from exporter import save_flights_json


# ============================================================
# Constantes de paths
# ============================================================

BASE_DIR = Path(__file__).parent
CONFIG_DIR = BASE_DIR / "config"
OUTPUT_DIR = BASE_DIR / "data" / "outputs"  # donde guardaremos los JSON


# ============================================================
# Carga de configuración
# ============================================================

def load_routes() -> List[Dict[str, Any]]:
    """
    Carga la lista de rutas origen–destino desde config/routes.json.

    Estructura esperada:
      [
        {"from": "LHR", "to": "DFW"},
        {"from": "LHR", "to": "LAX"},
        ...
      ]

    :return: lista de dicts con claves "from" y "to"
    """
    with open(CONFIG_DIR / "routes.json", encoding="utf-8") as f:
        return json.load(f)


def get_date_window() -> List[date]:
    """
    Genera la lista de fechas desde FROM_DATE hasta FROM_DATE + DATE_WINDOW_DAYS,
    usando distintas frecuencias según la lejanía:

    - 0–30 días desde FROM_DATE: cada 1 día
    - 31–90 días: cada 3 días
    - >90 días: cada 7 días

    Esto cumple el requisito de “diferentes frecuencias de scraping
    en función del rango de fechas de salida”.

    :return: lista de objetos date que se usarán en las búsquedas
    """
    start = datetime.strptime(FROM_DATE, "%Y-%m-%d").date()
    end = start + timedelta(days=DATE_WINDOW_DAYS - 1)

    dates: List[date] = []
    current = start

    while current <= end:
        days_from_start = (current - start).days

        if days_from_start <= 30:
            step = 1
        elif days_from_start <= 90:
            step = 3
        else:
            step = 7

        dates.append(current)
        current += timedelta(days=step)

    return dates


# ============================================================
# Punto de entrada principal
# ============================================================

def main() -> None:
    """
    Punto de entrada del scraper completo.

    Flujo:
    - Carga rutas.
    - Calcula ventana de fechas.
    - Para cada fecha y cada ruta:
        * llama a scrape_one_flight
        * acumula todos los flights en memoria
    - Si hay resultados, genera un JSON y lo guarda (y opcionalmente lo sube a Drive).
    """
    routes = load_routes()
    dates = get_date_window()

    all_flights = []

    for d in dates:
        print(f"\n=== Buscando fecha {d.isoformat()} ===")
        human_pause(1.5, 3.0)  # pausa entre fechas

        for route in routes:
            origin = route["from"]
            dest = route["to"]

            print(f"  -> {origin} -> {dest}")
            human_pause(1.0, 2.5)  # pausa entre rutas

            flights = scrape_one_flight(origin=origin, dest=dest, search_date=d)

            print(f"     {len(flights)} vuelos encontrados para esa combinación.")
            all_flights.extend(flights)

        human_pause(2.0, 4.0)  # pausa extra al terminar esta fecha

    print("\n=== Resumen final ===")
    print(f"Total de vuelos recogidos: {len(all_flights)}")

    if all_flights:
        # from_date y to_date para metadata (primer y último día de la ventana real usada)
        from_date = dates[0]
        to_date = dates[-1]

        save_flights_json(
            flights=all_flights,
            output_dir=OUTPUT_DIR,
            routes=routes,
            from_date=from_date,
            to_date=to_date,
        )
    else:
        print("No se recogieron vuelos, no se genera JSON.")


if __name__ == "__main__":
    main()
