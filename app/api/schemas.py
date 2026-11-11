from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.models import AntennaReading, PodHealthReport

MAX_METRICS = 20
MAX_METRIC_LENGTH = 50
POSITION_DECIMALS = 2


def _clean_metric(value: str) -> str:
    cleaned = value.strip().strip(",").strip()
    if "," in cleaned:
        raise ValueError("Una métrica no puede contener comas")
    return cleaned


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Metric = Annotated[str, StringConstraints(max_length=MAX_METRIC_LENGTH), AfterValidator(_clean_metric)]


class AntennaReadingIn(BaseModel):
    name: Name
    pod: Name
    distance: float = Field(ge=0)
    metrics: list[Metric] = Field(max_length=MAX_METRICS)

    def to_reading(self) -> AntennaReading:
        return AntennaReading(
            antenna_name=self.name,
            pod=self.pod,
            distance=self.distance,
            metrics=tuple(self.metrics),
        )


class PodHealthRequest(BaseModel):
    antenas: list[AntennaReadingIn] = Field(min_length=1)

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "antenas": [
                        {
                            "name": "antena0",
                            "pod": "Anakin Skywalker",
                            "distance": 485.6956,
                            "metrics": ["590C", "1MWh", "110C", ""],
                        },
                        {
                            "name": "antena1",
                            "pod": "Anakin Skywalker",
                            "distance": 266.0832,
                            "metrics": ["590C", "", "110C", "60%"],
                        },
                        {
                            "name": "antena2",
                            "pod": "Anakin Skywalker",
                            "distance": 600.5,
                            "metrics": ["1MWh", "", "60%", ""],
                        },
                    ]
                }
            ]
        }
    )

    def to_readings(self) -> list[AntennaReading]:
        return [reading.to_reading() for reading in self.antenas]


class PositionOut(BaseModel):
    x: float
    y: float


class PodHealthResponse(BaseModel):
    pod: str
    position: PositionOut
    metrics: str

    @classmethod
    def from_report(cls, report: PodHealthReport) -> "PodHealthResponse":
        return cls(
            pod=report.pod,
            position=PositionOut(
                x=round(report.position.x, POSITION_DECIMALS),
                y=round(report.position.y, POSITION_DECIMALS),
            ),
            metrics=report.metrics,
        )


class SplitReadingIn(BaseModel):
    pod: Name
    distance: float = Field(ge=0)
    message: list[Metric] = Field(max_length=MAX_METRICS)

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"pod": "Anakin Skywalker", "distance": 485.6956, "message": ["590C", "1MWh", "110C", ""]}]
        }
    )

    def to_reading(self, antenna_name: str) -> AntennaReading:
        return AntennaReading(
            antenna_name=antenna_name,
            pod=self.pod,
            distance=self.distance,
            metrics=tuple(self.message),
        )


class SplitReadingOut(BaseModel):
    antena: str
    pod: str
    distance: float
    message: list[str]

    @classmethod
    def from_reading(cls, reading: AntennaReading) -> "SplitReadingOut":
        return cls(
            antena=reading.antenna_name,
            pod=reading.pod,
            distance=reading.distance,
            message=list(reading.metrics),
        )
