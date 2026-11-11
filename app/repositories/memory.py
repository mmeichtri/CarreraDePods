from threading import Lock

from app.models import AntennaReading


class InMemoryReadingRepository:
    def __init__(self) -> None:
        self._readings: dict[str, dict[str, AntennaReading]] = {}
        self._latest_pod: str | None = None
        self._lock = Lock()

    def save(self, reading: AntennaReading) -> None:
        with self._lock:
            self._readings.setdefault(reading.pod, {})[reading.antenna_name] = reading
            self._latest_pod = reading.pod

    def find_by_pod(self, pod: str) -> list[AntennaReading]:
        with self._lock:
            return list(self._readings.get(pod, {}).values())

    def latest_pod(self) -> str | None:
        with self._lock:
            return self._latest_pod
