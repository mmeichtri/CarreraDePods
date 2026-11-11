"""Reconstrucción de las métricas del pod a partir de lo recibido en cada antena.

Modelo: cada antena recibe el mensaje real corrido una cantidad de posiciones a izquierda o derecha, completando
con "" lo que queda fuera. Un "" también puede ser una métrica perdida.

Se buscan, por backtracking, los desfasajes de cada antena tales que:
  1. los valores que caen en la misma posición coincidan;
  2. todas las posiciones del mensaje queden completas;
  3. todo desfasaje esté justificado: una antena corrida debe compartir al menos
     una métrica, en la misma posición, con una antena ya anclada, siendo anclas
     las antenas sin desfasaje. Sin esta regla, un mismo mensaje corrido podría
     "rellenar" sus propios huecos (p. ej. 590C,590C,110C,110C).

Si hay exactamente un mensaje posible se devuelve; si no hay ninguno o hay más
de uno, el mensaje no puede determinarse.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from app.models import InvalidInputError, NotDeterminedError

METRICS_SEPARATOR = ","

Message = tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _Received:
    values: Message
    filled: tuple[int, ...]


def get_message(*messages: Sequence[str]) -> str:
    return METRICS_SEPARATOR.join(decode(messages))


def decode(messages: Sequence[Sequence[str]]) -> list[str]:
    received = _normalize(messages)
    length = max(len(r.values) for r in received)

    solutions: set[Message] = set()
    _search(received, [], ("",) * length, solutions)

    if not solutions:
        raise NotDeterminedError("Los mensajes recibidos no permiten reconstruir las métricas")
    if len(solutions) > 1:
        raise NotDeterminedError("Los mensajes recibidos son ambiguos")
    return list(solutions.pop())


def _normalize(messages: Sequence[Sequence[str]]) -> list[_Received]:
    if not messages:
        raise InvalidInputError("Se requiere al menos un mensaje")
    received = []
    for message in messages:
        if not all(isinstance(value, str) for value in message):
            raise InvalidInputError("Las métricas deben ser strings")
        values = tuple(value.strip() for value in message)
        filled = tuple(i for i, value in enumerate(values) if value)
        if filled:
            received.append(_Received(values, filled))
    if not received:
        raise NotDeterminedError("Ninguna antena recibió métricas")
    return received


def _search(received: list[_Received], offsets: list[int], merged: Message, solutions: set[Message]) -> None:
    if len(solutions) > 1:
        return

    if len(offsets) == len(received):
        if all(merged) and _shifts_are_justified(received, offsets):
            solutions.add(merged)
        return

    current = received[len(offsets)]
    for offset in range(-current.filled[0], len(merged) - current.filled[-1]):
        placed = _place(current, offset, merged)
        if placed is not None:  # None = choca con lo ya ubicado, se descarta la rama
            _search(received, [*offsets, offset], placed, solutions)


def _place(current: _Received, offset: int, merged: Message) -> Message | None:
    result = list(merged)
    for i in current.filled:
        position = i + offset
        if result[position] and result[position] != current.values[i]:
            return None
        result[position] = current.values[i]
    return tuple(result)


def _shifts_are_justified(received: list[_Received], offsets: list[int]) -> bool:
    anchored = {i for i, offset in enumerate(offsets) if offset == 0}
    pending = set(range(len(received))) - anchored

    changed = True
    while pending and changed:
        changed = False
        for j in list(pending):
            if any(_share_metric(received[i], offsets[i], received[j], offsets[j]) for i in anchored):
                anchored.add(j)
                pending.discard(j)
                changed = True
    return not pending


def _share_metric(a: _Received, offset_a: int, b: _Received, offset_b: int) -> bool:
    for i in a.filled:
        j = i + offset_a - offset_b
        if 0 <= j < len(b.values) and b.values[j] == a.values[i]:
            return True
    return False
