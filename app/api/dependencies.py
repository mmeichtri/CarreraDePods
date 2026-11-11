import secrets
from functools import lru_cache
from typing import Annotated

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

from app.core.config import get_settings
from app.repositories.dynamodb import DynamoReadingRepository
from app.repositories.memory import InMemoryReadingRepository
from app.services.pod_health import ReadingRepository


@lru_cache
def get_repository() -> ReadingRepository:
    table_name = get_settings().readings_table
    if table_name:
        return DynamoReadingRepository(table_name)
    return InMemoryReadingRepository()


api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(api_key: Annotated[str | None, Security(api_key_header)]) -> None:
    expected = get_settings().api_key
    if api_key is None or not secrets.compare_digest(api_key.encode(), expected.encode()):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "API key inválida o ausente",
            headers={"WWW-Authenticate": "ApiKey"},
        )
