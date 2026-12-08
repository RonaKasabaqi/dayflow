"""Configuration for ingestion: which cities to fetch and how to reach Postgres."""

import os
from dataclasses import dataclass
from pathlib import Path

import yaml
from dotenv import load_dotenv

# cities.yaml sits next to this file, so the path works from any working directory.
CITIES_FILE = Path(__file__).parent / "cities.yaml"


@dataclass(frozen=True)
class City:
    key: str  # lowercase id used in the CLI and in bronze.city, e.g. "prishtina"
    name: str  # display name, e.g. "Prishtina"
    latitude: float
    longitude: float
    timezone: str  # IANA name, e.g. "Europe/Belgrade"

    def __post_init__(self) -> None:
        # Fail early on typos in cities.yaml instead of sending bad values to the API.
        if not isinstance(self.latitude, (int, float)) or not -90 <= self.latitude <= 90:
            raise ValueError(f"{self.key}: latitude must be a number in [-90, 90], got {self.latitude!r}")
        if not isinstance(self.longitude, (int, float)) or not -180 <= self.longitude <= 180:
            raise ValueError(f"{self.key}: longitude must be a number in [-180, 180], got {self.longitude!r}")


def load_cities(path: Path = CITIES_FILE) -> dict[str, City]:
    """Read cities.yaml and return {key: City}."""
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    cities: dict[str, City] = {}
    for key, fields in data["cities"].items():
        key = key.lower()
        cities[key] = City(key=key, **fields)
    return cities


def get_city(name: str, path: Path = CITIES_FILE) -> City:
    """Return one city by key, case-insensitive. Raises ValueError for unknown names."""
    cities = load_cities(path)
    key = name.strip().lower()
    if key not in cities:
        valid = ", ".join(sorted(cities))
        raise ValueError(f"Unknown city {name!r}. Valid cities: {valid}")
    return cities[key]


@dataclass(frozen=True)
class DbSettings:
    host: str
    port: int
    user: str
    password: str
    dbname: str

    @classmethod
    def from_env(cls) -> "DbSettings":
        """Build settings from environment variables (loads .env for local runs)."""
        load_dotenv()  # does not override variables that are already set
        missing = [v for v in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB") if not os.getenv(v)]
        if missing:
            raise RuntimeError(f"Missing environment variables: {', '.join(missing)} (see .env.example)")
        return cls(
            # The script runs on your machine, and Docker publishes Postgres on localhost.
            host=os.getenv("POSTGRES_HOST", "localhost"),
            port=int(os.getenv("POSTGRES_PORT", "5432")),
            user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],
            dbname=os.environ["POSTGRES_DB"],
        )

    def conninfo(self) -> str:
        """Connection string for psycopg.connect()."""
        return (
            f"host={self.host} port={self.port} user={self.user} "
            f"password={self.password} dbname={self.dbname}"
        )

    def __repr__(self) -> str:
        # Never print the password in logs or tracebacks.
        return f"DbSettings(host={self.host!r}, port={self.port}, user={self.user!r}, dbname={self.dbname!r})"
