from typing import Any

from fastapi import status
from pydantic import BaseModel


class ErrorResponse(BaseModel):
    detail: str


Responses = dict[int | str, dict[str, Any]]


BAD_REQUEST: Responses = {
    status.HTTP_400_BAD_REQUEST: {
        "model": ErrorResponse,
        "description": "Lecturas incoherentes (antena desconocida o repetida, pods distintos)",
    }
}

UNKNOWN_ANTENNA: Responses = {
    status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse, "description": "Antena desconocida"}
}

NOT_FOUND: Responses = {
    status.HTTP_404_NOT_FOUND: {
        "model": ErrorResponse,
        "description": "No hay suficiente información o no se puede determinar la posición o las métricas",
    }
}

UNAUTHORIZED: Responses = {
    status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse, "description": "API key inválida o ausente"}
}
