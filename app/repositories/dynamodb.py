from typing import Any

import boto3

from app.models import AntennaReading

_POD_PREFIX = "POD#"
_ANTENNA_PREFIX = "ANTENNA#"
_META_KEY = {"pk": {"S": "META"}, "sk": {"S": "LATEST_POD"}}


class DynamoReadingRepository:
    def __init__(self, table_name: str, client: Any | None = None) -> None:
        self._table_name = table_name
        self._client = client or boto3.client("dynamodb")

    def save(self, reading: AntennaReading) -> None:
        item = {
            "pk": {"S": _POD_PREFIX + reading.pod},
            "sk": {"S": _ANTENNA_PREFIX + reading.antenna_name},
            "distance": {"N": repr(reading.distance)},
            "metrics": {"L": [{"S": word} for word in reading.metrics]},
        }
        latest = {**_META_KEY, "pod": {"S": reading.pod}}
        self._client.transact_write_items(
            TransactItems=[
                {"Put": {"TableName": self._table_name, "Item": item}},
                {"Put": {"TableName": self._table_name, "Item": latest}},
            ]
        )

    def find_by_pod(self, pod: str) -> list[AntennaReading]:
        response = self._client.query(
            TableName=self._table_name,
            KeyConditionExpression="pk = :pk AND begins_with(sk, :prefix)",
            ExpressionAttributeValues={
                ":pk": {"S": _POD_PREFIX + pod},
                ":prefix": {"S": _ANTENNA_PREFIX},
            },
            ConsistentRead=True,
        )
        return [self._to_reading(pod, item) for item in response["Items"]]

    def latest_pod(self) -> str | None:
        response = self._client.get_item(
            TableName=self._table_name, Key=_META_KEY, ConsistentRead=True
        )
        item = response.get("Item")
        return item["pod"]["S"] if item else None

    @staticmethod
    def _to_reading(pod: str, item: dict[str, Any]) -> AntennaReading:
        return AntennaReading(
            antenna_name=item["sk"]["S"].removeprefix(_ANTENNA_PREFIX),
            pod=pod,
            distance=float(item["distance"]["N"]),
            metrics=tuple(word["S"] for word in item["metrics"]["L"]),
        )
