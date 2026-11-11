import pytest

from app.models import InvalidInputError, NotDeterminedError, Point
from app.services.location import get_location, locate

ANTENNAS = {"antena0": Point(-500, -200), "antena1": Point(100, -100), "antena2": Point(500, 100)}


def distances_from(point: Point, antennas=ANTENNAS) -> list[float]:
    return [point.distance_to(position) for position in antennas.values()]


def test_get_location_tolerates_float32_rounding():
    # Las distancias llegan como float32: se redondean a 3 decimales y el punto se sigue encontrando.
    distances = [round(d, 3) for d in distances_from(Point(-100, 75.5))]

    x, y = get_location(*distances)

    assert (x, y) == (pytest.approx(-100, abs=0.01), pytest.approx(75.5, abs=0.01))


def test_distances_that_do_not_intersect_cannot_be_located():
    with pytest.raises(NotDeterminedError, match="inconsistentes"):
        locate([100.0, 115.5, 142.7], ANTENNAS)


@pytest.mark.parametrize(
    "distances",
    [[1.0, 2.0], [-1.0, 2.0, 3.0]],
    ids=["faltan distancias", "negativa"],
)
def test_invalid_distances_are_rejected(distances):
    with pytest.raises(InvalidInputError):
        locate(distances, ANTENNAS)


def test_aligned_antennas_are_rejected():
    aligned = {f"a{i}": Point(i * 100, i * 100) for i in range(3)}

    with pytest.raises(ValueError, match="alineadas"):
        locate([1.0, 2.0, 3.0], aligned)
