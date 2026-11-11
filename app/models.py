from dataclasses import dataclass
from math import hypot


@dataclass(frozen=True, slots=True)
class Point:
    x: float
    y: float

    def distance_to(self, other: "Point") -> float:
        return hypot(self.x - other.x, self.y - other.y)


@dataclass(frozen=True, slots=True)
class AntennaReading:
    antenna_name: str
    pod: str
    distance: float
    metrics: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PodHealthReport:
    pod: str
    position: Point
    metrics: str


class InvalidInputError(ValueError):
    """Datos incoherentes: antena desconocida o repetida, pods mezclados, distancias inválidas. → 400"""


class NotDeterminedError(Exception):
    """No se puede determinar la posición o las métricas, o faltan lecturas de alguna antena. → 404"""
