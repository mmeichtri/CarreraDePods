from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

from app.api.dependencies import get_repository, verify_api_key
from app.api.errors import BAD_REQUEST, NOT_FOUND, UNAUTHORIZED, UNKNOWN_ANTENNA
from app.api.schemas import PodHealthRequest, PodHealthResponse, SplitReadingIn, SplitReadingOut
from app.models import InvalidInputError, NotDeterminedError
from app.services import pod_health
from app.services.pod_health import ReadingRepository

router = APIRouter(dependencies=[Depends(verify_api_key)], responses=UNAUTHORIZED)

RepositoryDep = Annotated[ReadingRepository, Depends(get_repository)]


@router.post(
    "/podhealth/",
    response_model=PodHealthResponse,
    summary="Posición y métricas del pod",
    tags=["podhealth"],
    responses={**BAD_REQUEST, **NOT_FOUND},
)
def post_podhealth(request: PodHealthRequest) -> PodHealthResponse:
    try:
        report = pod_health.analyze(request.to_readings())
    except InvalidInputError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except NotDeterminedError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return PodHealthResponse.from_report(report)


@router.post(
    "/podhealth_split/{antena_name}",
    response_model=SplitReadingOut,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar la lectura de una antena",
    tags=["podhealth_split"],
    responses=UNKNOWN_ANTENNA,
)
def post_reading(
    antena_name: Annotated[str, Path(min_length=1, max_length=100)],
    reading: SplitReadingIn,
    repository: RepositoryDep,
) -> SplitReadingOut:
    try:
        stored = pod_health.register_reading(repository, reading.to_reading(antena_name))
    except InvalidInputError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return SplitReadingOut.from_reading(stored)


@router.get(
    "/podhealth_split/",
    response_model=PodHealthResponse,
    summary="Posición y métricas con las lecturas acumuladas",
    tags=["podhealth_split"],
    responses=NOT_FOUND,
)
def get_pod_health(
    repository: RepositoryDep,
    pod: Annotated[
        str | None,
        Query(
            min_length=1, max_length=100, description="Pod a consultar; por defecto, el de la última lectura recibida"
        ),
    ] = None,
) -> PodHealthResponse:
    try:
        report = pod_health.resolve(repository, pod)
    except NotDeterminedError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return PodHealthResponse.from_report(report)
