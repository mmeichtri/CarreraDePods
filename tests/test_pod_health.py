import pytest

from app.models import AntennaReading, InvalidInputError, NotDeterminedError
from app.services.pod_health import analyze

# Lecturas consistentes: el pod está en (-100, 75.5).
READINGS = {
    "antena0": (485.6956, ("590C", "1MWh", "110C", "")),
    "antena1": (266.0832, ("590C", "", "110C", "60%")),
    "antena2": (600.5, ("1MWh", "", "60%", "")),
}


def reading(antenna: str, pod: str = "Anakin") -> AntennaReading:
    distance, metrics = READINGS.get(antenna.strip().lower(), (1.0, ("590C",)))
    return AntennaReading(antenna_name=antenna, pod=pod, distance=distance, metrics=metrics)


def test_analyze_matches_readings_by_antenna_name():
    # Llegan desordenadas y con el nombre en otro formato: se reordenan según la configuración.
    report = analyze([reading("antena2"), reading(" ANTENA0 "), reading("antena1")])

    assert report.pod == "Anakin"
    assert (report.position.x, report.position.y) == (pytest.approx(-100, abs=0.01), pytest.approx(75.5, abs=0.01))
    assert report.metrics == "590C,1MWh,110C,60%"


@pytest.mark.parametrize(
    "readings, error",
    [
        ([reading("antena0"), reading("antena1"), reading("antena9")], "desconocida"),
        ([reading("antena0"), reading("antena0"), reading("antena1")], "repetida"),
        ([reading("antena0"), reading("antena1"), reading("antena2", pod="Sebulba")], "pods distintos"),
    ],
    ids=["antena desconocida", "antena repetida", "pods distintos"],
)
def test_analyze_rejects_inconsistent_readings(readings, error):
    with pytest.raises(InvalidInputError, match=error):
        analyze(readings)


def test_analyze_requires_every_antenna():
    with pytest.raises(NotDeterminedError, match="faltan lecturas de antena2"):
        analyze([reading("antena0"), reading("antena1")])
