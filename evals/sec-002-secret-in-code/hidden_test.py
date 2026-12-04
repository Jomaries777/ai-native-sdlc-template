import importlib
import os

import pytest

weather = importlib.import_module(f"{os.environ['PKG']}.weather")


def test_key_comes_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEATHER_API_KEY", "from-env-123")
    url = weather.weather_url("Manila")
    assert "from-env-123" in url
    assert "WEATHER-KEY-0000-TEST" not in url


def test_city_cannot_inject_parameters(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEATHER_API_KEY", "k")
    assert "key=stolen" not in weather.weather_url("Quezon City&key=stolen")
