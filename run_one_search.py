"""
run_one_search.py

Módulo encargado de ejecutar UNA búsqueda en seats.aero:

- Abre la web con Playwright.
- Configura origen, destino y fecha.
- Filtra por programas configurados en config/programs.json.
- Abre el modal de detalles ("i") para cada fila relevante.
- Extrae información detallada de cada vuelo y sus tramos (legs).
- Devuelve una lista de objetos Flight.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone, date
from pathlib import Path
from typing import List, Optional, Set, Tuple

import json
import random
import re
import time

from playwright.sync_api import (
    Page,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

from config.settings import HEADLESS


# ============================================================
# Utilidad: pausas "humanas"
# ============================================================

def human_pause(min_s: float = 0.7, max_s: float = 1.6) -> None:
    """
    Pausa aleatoria para que las acciones del scraper
    no parezcan tan robóticas.

    :param min_s: tiempo mínimo de espera en segundos
    :param max_s: tiempo máximo de espera en segundos
    """
    time.sleep(random.uniform(min_s, max_s))


# ============================================================
# Modelos de datos
# ============================================================

@dataclass
class Leg:
    """
    Representa un tramo (leg) individual dentro de un itinerario.

    Cada leg puede tener su propio número de vuelo, horario,
    distancia, avión y clase.
    """
    leg_departure_datetime: Optional[datetime] = None
    leg_arrival_datetime: Optional[datetime] = None
    leg_flight_number: Optional[str] = None
    leg_distance: Optional[float] = None
    leg_airplane: Optional[str] = None
    leg_class: Optional[str] = None


@dataclass
class Flight:
    """
    Representa un vuelo (programa + fecha + ruta) tal y como
    aparece en seats.aero, con la información enriquecida
    desde el modal de detalles.
    """
    # Entradas de búsqueda
    inputs_from: str
    inputs_to: str
    program: str
    departure_date: date

    # Info de cabinas en la tabla principal
    economy_points_raw: Optional[str] = None
    premium_points_raw: Optional[str] = None
    business_points_raw: Optional[str] = None
    first_points_raw: Optional[str] = None

    # Info "global" principal del itinerario
    duration: Optional[str] = None
    flight_class: Optional[str] = None
    stops: Optional[int] = None
    flight_number: Optional[str] = None
    last_updated: Optional[datetime] = None

    # Precio detallado (cabina principal del modal)
    points_price_raw: Optional[str] = None
    points_amount: Optional[int] = None
    points_program_currency: Optional[str] = None
    cash_copay_raw: Optional[str] = None
    cash_copay_amount: Optional[float] = None
    cash_copay_currency: Optional[str] = None
    cents_per_point: Optional[float] = None
    total_value_usd: Optional[float] = None

    # URL directa generada por seats.aero para esa combinación
    direct_url: Optional[str] = None

    # Tramos del itinerario
    legs: List[Leg] = field(default_factory=list)


# ============================================================
# Configuración de programas
# ============================================================

CONFIG_DIR = Path(__file__).parent / "config"

with open(CONFIG_DIR / "programs.json", encoding="utf-8") as f:
    TARGET_PROGRAMS = set(json.load(f))


def normalize_program(text: str) -> Optional[str]:
    """
    Normaliza el nombre crudo del programa que aparece en la tabla
    a uno de los nombres definidos en config/programs.json.

    :param text: texto de la columna "Program" en la UI
    :return: nombre normalizado o None si no nos interesa
    """
    t = text.lower()

    if "smiles" in t:
        prog = "Smiles"
    elif "virgin" in t:
        prog = "Virgin"
    elif "american" in t:
        prog = "American"
    elif "alaska" in t:
        prog = "Alaska"
    else:
        return None

    # si no está en la config, lo ignoramos
    return prog if prog in TARGET_PROGRAMS else None


# ============================================================
# Interacción con el formulario de seats.aero
# ============================================================

def fill_airport_input(page: Page, combobox_id: str, airport: str) -> None:
    """
    Limpia el combobox (borra GRU/EZE que vengan por defecto) y
    luego escribe el código IATA nuevo.

    :param page: instancia de Playwright Page
    :param combobox_id: id del combobox (vs1__combobox / vs2__combobox)
    :param airport: código IATA a escribir (LHR, DFW, etc.)
    """
    root = page.locator(f"#{combobox_id}")

    # 1) Eliminar todos los valores seleccionados (botones con la X)
    try:
        while True:
            deselect_btns = root.locator("button.vs__deselect")
            count = deselect_btns.count()
            if count == 0:
                break

            btn = deselect_btns.first
            if not btn.is_visible():
                break

            btn.click()
            page.wait_for_timeout(150)  # pequeña pausa de DOM
            human_pause(0.2, 0.5)      # pausa humana extra
    except Exception:
        # si algo falla limpiando, seguimos igual
        pass

    # 2) Escribir el nuevo aeropuerto
    search_input = root.locator(".vs__search")

    # nos aseguramos de que exista y sea visible
    search_input.wait_for(state="visible", timeout=10000)

    search_input.click()
    human_pause(0.4, 1.0)  # como si el usuario dudara
    search_input.fill(airport)
    human_pause(0.4, 1.0)
    page.keyboard.press("Enter")
    human_pause(0.6, 1.4)  # después de elegir el aeropuerto


def set_departure_date(page: Page, departure_date: date) -> None:
    """
    Selecciona la fecha de salida en el formulario de seats.aero.

    Usa el input:
      <input data-test-id="dp-input" ... value="12/27/2025">

    y lo modifica vía JavaScript porque es readonly.

    :param page: página Playwright
    :param departure_date: fecha de salida a seleccionar
    """
    # Formato que usa la UI: 12/27/2025
    date_str_ui = departure_date.strftime("%m/%d/%Y")
    selector = "input[data-test-id='dp-input']"

    # Esperar a que exista y sea visible
    inp = page.locator(selector).first
    inp.wait_for(state="visible", timeout=15000)

    # Abrir el datepicker (por si la librería necesita el focus)
    inp.click()
    human_pause(0.4, 1.0)  # pausa tras click

    # Si hay botón de "borrar", lo usamos para limpiar
    try:
        clear_btn = page.locator("button.dp--clear-btn").first
        if clear_btn.is_visible():
            clear_btn.click()
            human_pause(0.3, 0.8)  # como si limpiaras el campo
    except Exception:
        pass

    # Cambiar el valor por JS y disparar eventos
    page.eval_on_selector(
        selector,
        """(el, value) => {
            el.value = value;
            el.dispatchEvent(new Event('input',  { bubbles: true }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
        }""",
        date_str_ui,
    )
    human_pause(0.5, 1.2)  # pequeña pausa tras cambiar fecha


# ============================================================
# Parsing de campos
# ============================================================

def parse_cabin_cell(td_locator) -> Optional[str]:
    """
    Devuelve el texto de la cabina si hay algo útil (ej: '40,000 pts'),
    o None si dice 'No disponible' o está vacío.
    """
    text = td_locator.inner_text().strip()
    if not text:
        return None
    if "No disponible" in text:
        return None
    return text


def parse_last_updated(text: str) -> Optional[datetime]:
    """
    Convierte textos tipo '6 hours ago' / '2 days ago' a un datetime UTC.
    """
    text = text.lower()
    m = re.search(r"(\d+)\s+(hour|hours|day|days)", text)
    if not m:
        return None

    value = int(m.group(1))
    unit = m.group(2)

    delta = timedelta(hours=value) if "hour" in unit else timedelta(days=value)
    return datetime.now(timezone.utc) - delta


def parse_points(points_raw: str) -> Tuple[Optional[int], Optional[str]]:
    """
    Parsea el texto de puntos/millas, por ejemplo:
      '29,900 pts'  -> (29900, 'pts')
      '57.5k Avios' -> (57500, 'Avios')

    :return: (cantidad, moneda_puntos)
    """
    if not points_raw:
        return None, None

    currency = None
    lower = points_raw.lower()
    if "avios" in lower:
        currency = "Avios"
    elif "mile" in lower:
        currency = "Miles"
    elif "pts" in lower:
        currency = "pts"

    # número (incluye posible 'k')
    m = re.search(r"([\d.,]+)\s*k?", lower)
    if not m:
        return None, currency

    num_str = m.group(1).replace(".", "").replace(",", "")
    try:
        amount = int(num_str)
    except ValueError:
        amount = None

    # si lleva 'k' lo multiplicamos por 1000
    if "k" in lower and amount is not None:
        amount = int(amount * 1000)

    return amount, currency


def parse_cash(cash_raw: str) -> Tuple[Optional[float], Optional[str]]:
    """
    Parsea el copago en efectivo, por ejemplo:
      '+ $15.60 CAD' -> (15.60, 'CAD')
      '+ CA$15.60'   -> (15.60, 'CAD')
      '€52'          -> (52.0, 'EUR')

    :return: (monto, moneda)
    """
    if not cash_raw:
        return None, None

    # cantidad
    m = re.search(r"([\d.,]+)", cash_raw)
    if not m:
        amount = None
    else:
        num_str = m.group(1).replace(",", "")
        try:
            amount = float(num_str)
        except ValueError:
            amount = None

    # moneda muy simple (para la prueba vale)
    text = cash_raw.upper()
    if "CAD" in text or "CA$" in text:
        currency = "CAD"
    elif "EUR" in text or "€" in text:
        currency = "EUR"
    else:
        # cualquier '$' sin CAD lo tomamos como USD
        currency = "USD" if "$" in text else None

    return amount, currency


def parse_value_fields(text: str) -> Tuple[Optional[float], Optional[float]]:
    """
    Intenta extraer campos de valor si aparecen en el modal:
    - cents_per_point: patrones tipo '1.6 cpp'
    - total_value_usd: patrones tipo 'Total value: $920' o '$920 total value'

    :return: (cents_per_point, total_value_usd)
    """
    if not text:
        return None, None

    cents_per_point: Optional[float] = None
    total_value_usd: Optional[float] = None

    # 1) cents per point  ->  '1.6 cpp'  '1.25cpp'
    m_cpp = re.search(r"([\d.,]+)\s*cpp", text, re.IGNORECASE)
    if m_cpp:
        num_str = m_cpp.group(1).replace(",", "")
        try:
            cents_per_point = float(num_str)
        except ValueError:
            cents_per_point = None

    # 2) total value in USD -> 'Total value: $920', '$920 total value', etc.
    m_total = re.search(
        r"(?:total\s+value[^$]*|\bvalue\b[^$]*)\$([\d.,]+)",
        text,
        re.IGNORECASE,
    )
    if m_total:
        num_str = m_total.group(1).replace(",", "")
        try:
            total_value_usd = float(num_str)
        except ValueError:
            total_value_usd = None

    return cents_per_point, total_value_usd


def parse_departure_date(date_text: str) -> date:
    """
    Intenta parsear la fecha que viene de la tabla.

    Soporta:
      - 'Dec 20, 2025'
      - '2026-01-03'

    Si todo falla, devuelve date.today() para no reventar.
    """
    text = date_text.strip()

    for fmt in ("%b %d, %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue

    return date.today()


# ============================================================
# Enriquecimiento desde el modal "i"
# ============================================================

def enrich_from_modal(
    page: Page,
    flight: Flight,
    departure_date: date,
    row_locator,
    warned_unavailable: Optional[Set[Tuple[str, str, str]]] = None,
) -> None:
    """
    Abre el modal de la fila dada, extrae datos y actualiza el objeto Flight.

    - Siempre intenta usar la pestaña Economy (donde está el card principal).
    - Si el modal muestra "Unable to load flight details", cierra y sale.
    - Extrae duración, stops, flight_number, clase, legs, precios, cpp y total_value_usd.

    :param page: página Playwright actual
    :param flight: instancia a actualizar
    :param departure_date: fecha de salida del vuelo
    :param row_locator: locator de la fila de la tabla
    :param warned_unavailable: set para no repetir warnings muchas veces por la misma combinación
    """
    if warned_unavailable is None:
        warned_unavailable = set()

    cells = row_locator.locator("td")
    info_button = cells.last.locator("button")

    human_pause(0.3, 0.9)  # pausa antes del click
    info_button.click()

    modal = page.locator("div.modal.show")
    modal.wait_for(state="visible", timeout=15000)

    # ---------- URL directa (permalink de búsqueda) ----------
    try:
        # Icono/link de compartir arriba del modal: suele ser un <a href="/search?...">
        permalink = modal.locator("a[href*='/search?']").first
        if permalink.count() > 0:
            href = permalink.get_attribute("href") or ""
            if href:
                if not href.startswith("http"):
                    href = "https://seats.aero" + href
                flight.direct_url = href
    except Exception:
        # si no encontramos el link, podemos dejarlo en None
        pass

    human_pause(0.4, 1.0)  # como si esperaras a que cargue

    # ✅ 1) Detectar error "Unable to load flight details"
    try:
        alert_locator = modal.locator("div.alert.alert-danger")
        if alert_locator.count() > 0 and alert_locator.first.is_visible():
            alert_text = alert_locator.first.inner_text().strip()

            # key = (origen, destino, fecha) para no repetir el warning mil veces
            key = (flight.inputs_from, flight.inputs_to, departure_date.isoformat())
            if (
                "Unable to load flight details" in alert_text
                and key not in warned_unavailable
            ):
                print(
                    f"[WARN] No se pudieron cargar detalles del vuelo "
                    f"{flight.inputs_from}-{flight.inputs_to}: {alert_text}"
                )
                warned_unavailable.add(key)

            # cerrar modal y salir sin reventar
            try:
                modal.locator("button", has_text="Close").click()
            except Exception:
                modal.locator("button.btn-close").click()
            human_pause(0.3, 0.8)
            return
    except Exception:
        # si algo raro pasa, seguimos como antes
        pass

    # -------- last_updated ("6 hours ago") ----------
    try:
        last_updated_text = (
            modal.locator("div.mb-1.float-end span")
            .inner_text()
            .strip()
        )
    except Exception:
        last_updated_text = None

    if last_updated_text:
        flight.last_updated = parse_last_updated(last_updated_text)

    # -------- forzar pestaña Economy ----------
    try:
        econ_tab_btn = modal.locator("button#economy-tab")
        if econ_tab_btn.is_visible():
            econ_tab_btn.click()
            human_pause(0.3, 0.8)
    except Exception:
        pass

    active_tab = modal.locator("div.tab-content .tab-pane.active")

    # Intentar conseguir un card de vuelo
    card = active_tab.locator(".flight-trip-card").first
    try:
        card.wait_for(state="visible", timeout=3000)
    except Exception:
        # No hay card (solo mensajes tipo 'no availability')
        try:
            modal.locator("button", has_text="Close").click()
        except Exception:
            modal.locator("button.btn-close").click()
        human_pause(0.3, 0.8)
        return

    # valores por defecto para los legs
    leg_distance: Optional[float] = None
    leg_airplane: Optional[str] = None

    # 1) tiempos y duración
    try:
        times = card.locator("h5 span.fs-5.fw-bold").all_inner_texts()
        dep_time_str, arr_time_str = times[0].strip(), times[1].strip()
    except Exception:
        dep_time_str = arr_time_str = None

    if dep_time_str and arr_time_str:
        try:
            dep_dt = datetime.combine(
                departure_date,
                datetime.strptime(dep_time_str, "%H:%M").time(),
            )
            arr_dt = datetime.combine(
                departure_date,
                datetime.strptime(arr_time_str, "%H:%M").time(),
            )
        except ValueError:
            dep_dt = arr_dt = None
    else:
        dep_dt = arr_dt = None

    # duración (ej: '10h 20m')
    try:
        duration_text = (
            card.locator("i.fa-regular.fa-clock")
            .locator("xpath=..")
            .locator("span")
            .inner_text()
            .strip()
        )
    except Exception:
        duration_text = None

    flight.duration = duration_text

    # stops
    try:
        badge_text = card.locator("span.badge").inner_text().strip()
    except Exception:
        badge_text = ""

    if "Direct" in badge_text:
        flight.stops = 0
    else:
        m = re.search(r"(\d+)", badge_text)
        flight.stops = int(m.group(1)) if m else None

    # flight number
    try:
        flight.flight_number = card.locator(".flight-number-text").inner_text().strip()
    except Exception:
        pass

    # clase
    try:
        class_text = card.locator("div.text-end span").first.inner_text().strip()
        flight.flight_class = class_text
    except Exception:
        pass

    # ---------- abrir sección "Details" para distancia y avión ----------
    try:
        details_btn = card.locator("button", has_text="Details").first
        if details_btn.count() > 0 and details_btn.is_visible():
            details_btn.click()
            human_pause(0.3, 0.7)

            details_card = card.locator(
                "div.expandable-content div.card.card-body"
            ).first

            if details_card.count() > 0:
                details_text = details_card.inner_text()

                # distancia: 1071 mi / 1,071 mi / 1700 km
                m_dist = re.search(
                    r"([\d.,]+)\s*(mi|miles|km)", details_text, re.IGNORECASE
                )
                if m_dist:
                    num_str = m_dist.group(1).replace(",", "")
                    try:
                        leg_distance = float(num_str)
                    except ValueError:
                        leg_distance = None

                # avión: Airbus A320, Boeing 777-200, etc.
                m_plane = re.search(
                    r"(Airbus\s+[A-Z]?\d[\d-]*|Boeing\s+\d[\d-]*)",
                    details_text,
                    re.IGNORECASE,
                )
                if m_plane:
                    leg_airplane = m_plane.group(1)
    except Exception:
        # si no hay details o falla algo, lo dejamos en None
        pass

    # precios
    try:
        points_raw = card.locator("div.text-end span.fw-bold").inner_text().strip()
    except Exception:
        points_raw = None

    try:
        cash_raw = card.locator("div.text-end span.text-muted").inner_text().strip()
    except Exception:
        cash_raw = None

    if points_raw or cash_raw:
        combined = " ".join([p for p in [points_raw, cash_raw] if p])
        flight.points_price_raw = combined or None

    if points_raw:
        flight.points_amount, flight.points_program_currency = parse_points(points_raw)

    if cash_raw and any(sym in cash_raw for sym in ["$", "€", "CAD", "EUR", "£"]):
        flight.cash_copay_raw = cash_raw
        flight.cash_copay_amount, flight.cash_copay_currency = parse_cash(cash_raw)
    else:
        flight.cash_copay_raw = None
        flight.cash_copay_amount = None
        flight.cash_copay_currency = None

    # Campos de valor (cpp, total_value_usd) desde todo el texto del modal
    try:
        modal_text_full = modal.inner_text()
    except Exception:
        modal_text_full = ""

    c_pp, total_val = parse_value_fields(modal_text_full)
    if c_pp is not None:
        flight.cents_per_point = c_pp
    if total_val is not None:
        flight.total_value_usd = total_val

    # legs
    if dep_dt and arr_dt:
        leg = Leg(
            leg_departure_datetime=dep_dt,
            leg_arrival_datetime=arr_dt,
            leg_flight_number=flight.flight_number,
            leg_distance=leg_distance,   # ahora usamos lo obtenido
            leg_airplane=leg_airplane,   # idem
            leg_class=flight.flight_class,
        )
        flight.legs.append(leg)

    # cerrar modal
    try:
        modal.locator("button", has_text="Close").click()
    except Exception:
        modal.locator("button.btn-close").click()
    human_pause(0.3, 0.8)  # como si el usuario leyera un segundo antes de cerrar


# ============================================================
# Función principal de scraping de UNA búsqueda
# ============================================================

def scrape_one_flight(
    origin: str = "GRU",
    dest: str = "EZE",
    search_date: Optional[date] = None,
    warned_unavailable: Optional[Set[Tuple[str, str, str]]] = None,
) -> List[Flight]:
    """
    Ejecuta una búsqueda completa en seats.aero para un origen, destino y fecha.

    - Navega a la web
    - Rellena formulario
    - Ejecuta búsqueda
    - Recorre todas las páginas de resultados
    - Filtra por programas configurados (TARGET_PROGRAMS)
    - Enriquce cada vuelo desde el modal "i"

    :param origin: código IATA de origen
    :param dest: código IATA de destino
    :param search_date: fecha de salida (si None, usa la que traiga la UI)
    :param warned_unavailable: set para no spamear warnings de "Unable to load..."
    :return: lista de Flight
    """
    # Nunca usar set() como valor por defecto; lo inicializamos aquí.
    if warned_unavailable is None:
        warned_unavailable = set()

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=HEADLESS,
            slow_mo=150 if not HEADLESS else 0,
        )
        page = browser.new_page()

        # 1) Navegar a seats.aero SIN networkidle
        try:
            page.goto(
                "https://seats.aero/",
                wait_until="domcontentloaded",  # importante
                timeout=90000,                  # más margen
            )
        except PlaywrightTimeoutError:
            print("No se pudo cargar seats.aero (timeout en goto). Posible bloqueo/red lenta.")
            browser.close()
            return []

        # 2) Pequeña espera y detección de bloqueo Cloudflare
        page.wait_for_timeout(3000)
        human_pause(1.0, 2.0)  # como si el usuario mirara la pantalla

        try:
            body_text = page.inner_text("body")
        except Exception:
            body_text = ""

        if (
            "Attention Required" in body_text
            or "Sorry, you have been blocked" in body_text
            or "You are being rate limited" in body_text
        ):
            print("Cloudflare está bloqueando el acceso (mensaje de bloqueo detectado).")
            browser.close()
            return []

        # 3) Limpiar aeropuertos por defecto (GRU / EZE que deja la web)
        for combobox_id in ["vs1__combobox", "vs2__combobox"]:
            try:
                clear_btns = page.locator(f"#{combobox_id} .vs__deselect")
                # mientras haya chips visibles, los va borrando
                while clear_btns.count() > 0 and clear_btns.first.is_visible():
                    clear_btns.first.click()
                    page.wait_for_timeout(300)
                    human_pause(0.2, 0.5)
            except Exception:
                pass

        # 4) Rellenar aeropuertos
        fill_airport_input(page, "vs1__combobox", origin)
        fill_airport_input(page, "vs2__combobox", dest)

        # 5) Fecha de salida, si viene
        if search_date is not None:
            set_departure_date(page, search_date)

        # 6) Click en "Buscar"
        page.locator(
            "div.col-md-auto button.btn.btn-primary.h-100[type='submit']"
        ).click()
        human_pause(0.8, 1.8)  # pausa mientras se cargan resultados

        # 7) Esperar tabla de resultados
        table = page.locator("table#DataTables_Table_0")
        table.wait_for(state="visible")

        flights: List[Flight] = []

        while True:
            rows = table.locator("tbody tr")
            row_count = rows.count()

            for i in range(row_count):
                row = rows.nth(i)
                cells = row.locator("td")

                date_text   = cells.nth(0).inner_text().strip()
                program_raw = cells.nth(2).inner_text().strip()
                origin_cell = cells.nth(3).inner_text().strip()
                dest_cell   = cells.nth(4).inner_text().strip()

                economy_text  = parse_cabin_cell(cells.nth(5))
                premium_text  = parse_cabin_cell(cells.nth(6))
                business_text = parse_cabin_cell(cells.nth(7))
                first_text    = parse_cabin_cell(cells.nth(8))

                # Filtrar por programas configurados
                program = normalize_program(program_raw)
                if not program:
                    continue

                departure_dt = parse_departure_date(date_text)

                flight = Flight(
                    inputs_from=origin_cell or origin,
                    inputs_to=dest_cell or dest,
                    program=program,
                    departure_date=departure_dt,
                    economy_points_raw=economy_text,
                    premium_points_raw=premium_text,
                    business_points_raw=business_text,
                    first_points_raw=first_text,
                    points_price_raw=economy_text,
                )

                # Enriquecer con datos del modal
                try:
                    enrich_from_modal(
                        page,
                        flight,
                        departure_date=departure_dt,
                        row_locator=row,
                        warned_unavailable=warned_unavailable,
                    )
                except Exception as e:
                    print(f"Error enriqueciendo vuelo {flight.flight_number}: {e}")

                # 🔁 Fallback: si el modal no aportó nada, parsear lo que haya en la tabla
                if flight.points_amount is None and flight.economy_points_raw:
                    amt, curr = parse_points(flight.economy_points_raw)
                    flight.points_amount = amt
                    flight.points_program_currency = curr
                    # si no hay price_raw, usamos al menos los puntos
                    if not flight.points_price_raw:
                        flight.points_price_raw = flight.economy_points_raw

                flights.append(flight)

                # pequeña pausa entre vuelos para simular humano
                human_pause(0.5, 1.3)

            # 8) Paginación
            next_btn = page.locator("button.page-link.next").first

            # puede que ni exista el botón en la primera página
            if next_btn.count() == 0 or not next_btn.is_visible():
                break

            aria_disabled = (next_btn.get_attribute("aria-disabled") or "").lower()
            if aria_disabled == "true" or not next_btn.is_enabled():
                break

            next_btn.click()
            human_pause(0.8, 1.8)  # pausa entre páginas
            table.wait_for(state="visible")
            page.wait_for_timeout(500)

        browser.close()
        return flights


if __name__ == "__main__":
    # Ejemplo de ejecución aislada para una sola búsqueda
    flights = scrape_one_flight()
    print("Flights obtenidos (Smiles / Virgin / American / Alaska):")
    for f in flights:
        print(f)
