import pytest

from ingestion.config import City, get_city, load_cities


def test_load_cities_has_three_cities():
    cities = load_cities()
    assert set(cities) == {"prishtina", "prizren", "peja"}


def test_get_city_is_case_insensitive():
    assert get_city("Prishtina").key == "prishtina"


def test_get_city_unknown_raises():
    with pytest.raises(ValueError, match="Valid cities"):
        get_city("tirana")


def test_city_rejects_bad_latitude():
    with pytest.raises(ValueError, match="latitude"):
        City(key="x", name="X", latitude=420, longitude=21.0, timezone="UTC")
