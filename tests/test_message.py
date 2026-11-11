import pytest

from app.models import NotDeterminedError
from app.services.message import get_message


@pytest.mark.parametrize(
    "messages",
    [
        # Ejemplo de la consigna: la antena2 llega corrida una posición a la izquierda.
        [["590C", "1MWh", "110C", ""], ["590C", "", "110C", "60%"], ["1MWh", "", "60%", ""]],
        [["590C", "", "", "60%"], ["", "1MWh", "", "60%"], ["590C", "", "110C", ""]],
        [["590C", "1MWh", "", ""], ["", "", "110C", "60%"], ["", "590C", "1MWh", "110C"]],
        [[" 590C", "1MWh ", "", ""], ["", "", " 110C ", "60%"], ["590C ", "", "110C", ""]],
    ],
    ids=["corrida a la izquierda", "sin desfasaje", "corrida a la derecha", "con espacios"],
)
def test_reconstructs_metrics(messages):
    assert get_message(*messages) == "590C,1MWh,110C,60%"


@pytest.mark.parametrize(
    "messages",
    [
        [["590C", "", "110C", "60%"], ["590C", "", "", "60%"], ["", "", "110C", ""]],
        [["590C", "1MWh", "110C", "60%"], ["600C", "1MWh", "110C", "60%"]],
        # Sin exigir una métrica en común, correr una copia daría 590C,590C,110C,110C.
        [["590C", "", "110C", ""], ["590C", "", "110C", ""], ["", "", "110C", ""]],
        # La segunda antena puede alinearse con cualquiera de las dos "A": A,B,A,C o A,C,A,B.
        [["A", "", "A", ""], ["", "A", "B", ""], ["", "C", "", ""], ["", "", "", "C"]],
    ],
    ids=["métrica faltante", "conflicto", "corrimiento sin respaldo", "ambiguo"],
)
def test_undeterminable_metrics(messages):
    with pytest.raises(NotDeterminedError):
        get_message(*messages)
