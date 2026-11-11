from collections.abc import Sequence
from dataclasses import replace

from app.core.config import get_settings
from app.models import AntennaReading, InvalidInputError, NotDeterminedError, PodHealthReport
from app.repositories.dynamodb import DynamoReadingRepository
from app.repositories.memory import InMemoryReadingRepository
from app.services.location import antenna_positions, locate
from app.services.message import get_message

ReadingRepository = InMemoryReadingRepository | DynamoReadingRepository


def analyze(readings: Sequence[AntennaReading]) -> PodHealthReport:
    ordered = _order_by_antenna(readings)
    pod = _single_pod(ordered)
    position = locate([r.distance for r in ordered], antenna_positions())
    metrics = get_message(*(r.metrics for r in ordered))
    return PodHealthReport(pod=pod, position=position, metrics=metrics)


def resolve_antenna(name: str) -> str:
    normalized = _normalize_name(name)
    if normalized not in _antenna_names():
        raise InvalidInputError(f"Antena desconocida: {name}")
    return normalized


def register_reading(repository: ReadingRepository, reading: AntennaReading) -> AntennaReading:
    normalized = replace(reading, antenna_name=resolve_antenna(reading.antenna_name))
    repository.save(normalized)
    return normalized


def resolve(repository: ReadingRepository, pod: str | None = None) -> PodHealthReport:
    target = pod or repository.latest_pod()
    if target is None:
        raise NotDeterminedError("No hay suficiente información: no se recibieron lecturas")

    readings = repository.find_by_pod(target)
    if not readings:
        raise NotDeterminedError(f"No hay suficiente información: no hay lecturas del pod {target}")
    return analyze(readings)



def _antenna_names() -> list[str]:
    return [_normalize_name(name) for name in get_settings().antennas]


def _order_by_antenna(readings: Sequence[AntennaReading]) -> list[AntennaReading]:
    by_name: dict[str, AntennaReading] = {}
    for reading in readings:
        name = resolve_antenna(reading.antenna_name)
        if name in by_name:
            raise InvalidInputError(f"Antena repetida: {reading.antenna_name}")
        by_name[name] = reading

    missing = [name for name in _antenna_names() if name not in by_name]
    if missing:
        raise NotDeterminedError(f"No hay suficiente información: faltan lecturas de {', '.join(missing)}")

    return [by_name[name] for name in _antenna_names()]


def _single_pod(readings: Sequence[AntennaReading]) -> str:
    pods = {reading.pod for reading in readings}
    if len(pods) != 1:
        raise InvalidInputError("Las lecturas corresponden a pods distintos")
    return pods.pop()


def _normalize_name(name: str) -> str:
    return name.strip().casefold()
