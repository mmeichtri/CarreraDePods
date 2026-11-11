"""Cálculo de la posición del pod a partir de la distancia a cada antena (trilateración).

Restando la ecuación del círculo de la primera antena a la de cada una de las
demás se obtiene un sistema lineal en (x, y):

    2(xi - x0)·x + 2(yi - y0)·y = d0² - di² + xi² - x0² + yi² - y0²

Con 3 antenas quedan 2 ecuaciones con 2 incógnitas, que se resuelven por Cramer.
Al final se verifica que la posición respete cada distancia dentro de la tolerancia;
si no, las distancias son inconsistentes y la posición no puede determinarse.
"""

from collections.abc import Sequence

from app.core.config import get_settings
from app.models import InvalidInputError, NotDeterminedError, Point

ANTENNAS_REQUIRED = 3


def get_location(*distances: float) -> tuple[float, float]:
    point = locate(distances, antenna_positions())
    return point.x, point.y


def antenna_positions() -> dict[str, Point]:
    return {name: Point(x, y) for name, (x, y) in get_settings().antennas.items()}


def locate(distances: Sequence[float], antennas: dict[str, Point]) -> Point:
    positions = list(antennas.values())
    if len(positions) != ANTENNAS_REQUIRED:
        raise ValueError(f"Se requieren {ANTENNAS_REQUIRED} antenas")
    _validate(distances, ANTENNAS_REQUIRED)

    (p0, p1, p2), (d0, d1, d2) = positions, distances

    a1, b1 = 2 * (p1.x - p0.x), 2 * (p1.y - p0.y)
    c1 = d0**2 - d1**2 + p1.x**2 - p0.x**2 + p1.y**2 - p0.y**2
    a2, b2 = 2 * (p2.x - p0.x), 2 * (p2.y - p0.y)
    c2 = d0**2 - d2**2 + p2.x**2 - p0.x**2 + p2.y**2 - p0.y**2

    det = a1 * b2 - a2 * b1
    if det == 0:
        raise ValueError("Las antenas no pueden estar alineadas")

    point = Point(x=(c1 * b2 - c2 * b1) / det, y=(a1 * c2 - a2 * c1) / det)
    _ensure_consistent(point, distances, antennas)
    return point


def _validate(distances: Sequence[float], expected: int) -> None:
    if len(distances) != expected:
        raise InvalidInputError(f"Se esperaban {expected} distancias y se recibieron {len(distances)}")
    for distance in distances:
        if distance < 0:
            raise InvalidInputError(f"Distancia inválida: {distance}")


def _ensure_consistent(point: Point, distances: Sequence[float], antennas: dict[str, Point]) -> None:
    tolerance = get_settings().location_tolerance
    for (name, position), distance in zip(antennas.items(), distances):
        error = abs(point.distance_to(position) - distance)
        if error > tolerance:
            raise NotDeterminedError(f"Las distancias son inconsistentes (desvío de {error:.4f} en {name})")
