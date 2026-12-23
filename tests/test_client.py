import httpx
import pytest

import ingestion.client as client
from ingestion.config import get_city


def fake_fetch(outcomes):
    """Return a fake fetch() that answers with the given outcomes, one per call.
    An outcome is an HTTP status code (200, 503...) or the text "timeout"."""
    calls = iter(outcomes)

    def _fetch(url, params):
        outcome = next(calls)
        if outcome == "timeout":
            raise httpx.ReadTimeout("simulated timeout")
        request = httpx.Request("GET", url)
        response = httpx.Response(outcome, request=request)
        response.raise_for_status()
        return response

    return _fetch


@pytest.fixture
def sleeps(monkeypatch):
    """Record sleep durations instead of really sleeping."""
    recorded = []
    monkeypatch.setattr(client.time, "sleep", recorded.append)
    return recorded


def test_retries_then_succeeds(monkeypatch, sleeps):
    monkeypatch.setattr(client, "fetch", fake_fetch([503, 503, 200]))
    response = client.fetch_with_retry("http://test", {})
    assert response.status_code == 200
    assert sleeps == [1.0, 2.0]


def test_does_not_retry_400(monkeypatch, sleeps):
    monkeypatch.setattr(client, "fetch", fake_fetch([400]))
    with pytest.raises(httpx.HTTPStatusError):
        client.fetch_with_retry("http://test", {})
    assert sleeps == []


def test_gives_up_after_max_attempts(monkeypatch, sleeps):
    monkeypatch.setattr(client, "fetch", fake_fetch([503, 503, 503]))
    with pytest.raises(httpx.HTTPStatusError):
        client.fetch_with_retry("http://test", {})
    assert sleeps == [1.0, 2.0]


def test_retries_timeout(monkeypatch, sleeps):
    monkeypatch.setattr(client, "fetch", fake_fetch(["timeout", 200]))
    response = client.fetch_with_retry("http://test", {})
    assert response.status_code == 200
    assert sleeps == [1.0]


def test_build_params_requests_utc():
    params = client.build_params(get_city("prishtina"), ["pm10"])
    assert params["timezone"] == "UTC"
