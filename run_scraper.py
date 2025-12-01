from datetime import datetime, timedelta, date
import json
from pathlib import Path
from typing import List
from config.settings import FROM_DATE, DATE_WINDOW_DAYS
from run_one_search import scrape_one_flight, human_pause
from exporter import save_flights_json  # 👈 nuevo import


# directorio de config
BASE_DIR = Path(__file__).parent
CONFIG_DIR = BASE_DIR / "config"
OUTPUT_DIR = BASE_DIR / "data" / "outputs"  # donde guardaremos los JSON


def load_routes():
    with open(CONFIG_DIR / "routes.json", encoding="utf-8") as f:
        return json.load(f)  # lista de dicts: {"from": "LHR", "to": "DFW"}


def get_date_window() -> List[date]:
    """
    Genera la lista de fechas desde FROM_DATE hasta FROM_DATE + DATE_WINDOW_DAYS,
    pero usando distintas frecuencias según la lejanía:

    - 0–30 días desde FROM_DATE: cada 1 día
    - 31–90 días: cada 3 días
    - >90 días: cada 7 días

    Esto cumple el requisito de 'diferentes frecuencias de scraping
    en función del rango de fechas de salida'.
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


def main():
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
        # from_date y to_date para metadata (primer y último día de la ventana)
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
