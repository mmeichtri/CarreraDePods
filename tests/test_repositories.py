import boto3
import pytest
from moto import mock_aws

from app.models import AntennaReading
from app.repositories.dynamodb import DynamoReadingRepository
from app.repositories.memory import InMemoryReadingRepository


@pytest.fixture
def dynamo_repository(monkeypatch):
    # moto simula DynamoDB en memoria; las credenciales falsas aseguran que nunca se toque AWS.
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    with mock_aws():
        client = boto3.client("dynamodb")
        # Mismo esquema de claves que la tabla de template.yaml.
        client.create_table(
            TableName="readings",
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}],
            AttributeDefinitions=[
                {"AttributeName": "pk", "AttributeType": "S"},
                {"AttributeName": "sk", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        yield DynamoReadingRepository("readings", client)


@pytest.fixture(params=["memoria", "dynamodb"])
def repository(request):
    # Los dos repositorios tienen que comportarse igual: los mismos tests corren contra ambos.
    if request.param == "memoria":
        return InMemoryReadingRepository()
    return request.getfixturevalue("dynamo_repository")


def reading(antenna: str, pod: str = "Anakin", distance: float = 1.0, metrics=("590C",)) -> AntennaReading:
    return AntennaReading(antenna_name=antenna, pod=pod, distance=distance, metrics=metrics)


def test_keeps_last_reading_per_antenna(repository):
    assert repository.find_by_pod("Anakin") == []

    repository.save(reading("antena0", distance=1.0))
    repository.save(reading("antena1"))
    repository.save(reading("antena0", distance=2.0))

    distances = {r.antenna_name: r.distance for r in repository.find_by_pod("Anakin")}
    assert distances == {"antena0": 2.0, "antena1": 1.0}


def test_separates_pods_and_tracks_latest(repository):
    assert repository.latest_pod() is None

    repository.save(reading("antena0", pod="Anakin"))
    repository.save(reading("antena0", pod="Sebulba"))

    assert repository.latest_pod() == "Sebulba"
    assert [r.pod for r in repository.find_by_pod("Anakin")] == ["Anakin"]


def test_dynamo_keeps_empty_metrics_and_float32_distance(dynamo_repository):
    # Los "" son métricas perdidas en la transmisión: tienen que volver iguales.
    original = reading("antena2", distance=142.7000045776367, metrics=("", "590C", "", "1%"))

    dynamo_repository.save(original)

    assert dynamo_repository.find_by_pod("Anakin") == [original]


def test_dynamo_pod_named_meta_does_not_collide_with_latest_pod_record(dynamo_repository):
    dynamo_repository.save(reading("antena0", pod="META"))

    assert dynamo_repository.latest_pod() == "META"
    assert [r.antenna_name for r in dynamo_repository.find_by_pod("META")] == ["antena0"]
