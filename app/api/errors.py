from fastapi import status
from pydantic import BaseModel


class ErrorResponse(BaseModel):
    detail: str


BAD_REQUEST = {
    status.HTTP_400_BAD_REQUEST: {
        "model": ErrorResponse,
        "description": "Lecturas incoherentes (antena desconocida o repetida, pods distintos)",
    }
}

UNKNOWN_ANTENNA = {
    status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse, "description": "Antena desconocida"}
}

NOT_FOUND = {
    status.HTTP_404_NOT_FOUND: {
        "model": ErrorResponse,
        "description": "No hay suficiente información o no se puede determinar la posición o las métricas",
    }
}

UNAUTHORIZED = {
    status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse, "description": "API key inválida o ausente"}
}
