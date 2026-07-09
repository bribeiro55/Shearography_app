"""Single place that reads environment variables and validates them at
startup. Nothing else in the app should call os.environ directly (NF2:
fail fast on missing config, rather than failing on the first request).
"""

from __future__ import annotations

import os
from dataclasses import dataclass


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


@dataclass(frozen=True)
class MCATConfig:
    server: str
    database: str
    view: str
    username: str
    password: str


@dataclass(frozen=True)
class MappingConfig:
    csv_path: str


@dataclass(frozen=True)
class AppConfig:
    host: str
    port: int
    debug: bool
    mcat: MCATConfig
    mapping: MappingConfig
    max_samples_per_pt: int


def _require(name: str) -> str:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        raise ConfigError(f"Missing required environment variable: {name}")
    return value


def load_config() -> AppConfig:
    """Read and validate all environment variables. Raises ConfigError
    immediately if anything required is missing so the app refuses to
    start rather than failing on the first scan.
    """
    mcat = MCATConfig(
        server=_require("MCAT_SERVER"),
        database=_require("MCAT_DATABASE"),
        view=_require("MCAT_VIEW"),
        username=_require("MCAT_USERNAME"),
        password=_require("MCAT_PASSWORD"),
    )

    mapping = MappingConfig(
        csv_path=_require("MAPPING_CSV_PATH"),
    )

    host = os.environ.get("APP_HOST", "0.0.0.0")
    port_raw = os.environ.get("APP_PORT", "8050")
    try:
        port = int(port_raw)
    except ValueError as exc:
        raise ConfigError(f"APP_PORT must be an integer, got: {port_raw!r}") from exc

    debug = os.environ.get("APP_DEBUG", "false").strip().lower() in ("1", "true", "yes")

    max_samples_raw = os.environ.get("MAX_SAMPLES_PER_PT", "1000")
    try:
        max_samples_per_pt = int(max_samples_raw)
    except ValueError as exc:
        raise ConfigError(
            f"MAX_SAMPLES_PER_PT must be an integer, got: {max_samples_raw!r}"
        ) from exc

    return AppConfig(
        host=host,
        port=port,
        debug=debug,
        mcat=mcat,
        mapping=mapping,
        max_samples_per_pt=max_samples_per_pt,
    )
