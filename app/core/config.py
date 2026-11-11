from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PODS_", env_file=".env", extra="ignore")

    antennas: dict[str, tuple[float, float]] = {
        "antena0": (-500.0, -200.0),
        "antena1": (100.0, -100.0),
        "antena2": (500.0, 100.0),
    }

    location_tolerance: float = Field(default=0.01, gt=0)

    readings_table: str | None = None

    api_key: str = Field(min_length=16)


@lru_cache
def get_settings() -> Settings:
    return Settings()
