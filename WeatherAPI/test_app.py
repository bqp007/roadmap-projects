import json
import os
import unittest
from unittest import mock

import redis
import requests

from app import create_app

GOOD_BODY = json.dumps(
    {
        "currentConditions": {
            "datetime": "12:00:00",
            "temp": 20.0,
            "humidity": 50.0,
            "windspeed": 5.0,
            "conditions": "Clear",
        }
    }
).encode()


class FakeCache:
    """Stands in for Redis: same get/set, kept in a dict."""

    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value, ex=None):
        self.data[key] = value


def upstream_response(status, body):
    response = requests.Response()
    response.status_code = status
    response._content = body
    return response


class WeatherRouteTest(unittest.TestCase):
    def setUp(self):
        env = mock.patch.dict(os.environ, {"API_KEY": "test-key"})
        env.start()
        self.addCleanup(env.stop)
        self.app = create_app(cache=FakeCache(), limiter_storage_uri="memory://")
        self.client = self.app.test_client()

    def get(self, path, status=200, body=GOOD_BODY):
        """Request path with Visual Crossing faked; return (response, upstream mock)."""
        with mock.patch("weather_api.requests.get", return_value=upstream_response(status, body)) as upstream:
            return self.client.get(path), upstream

    def test_returns_weather_as_json(self):
        response, _ = self.get("/weather/Sydney,Australia")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["temperature"], 20.0)

    def test_second_request_is_served_from_cache(self):
        self.get("/weather/Sydney,Australia")
        _, upstream = self.get("/weather/Sydney,Australia")
        upstream.assert_not_called()

    def test_spellings_share_one_cache_entry(self):
        self.get("/weather/Sydney,Australia")
        _, upstream = self.get("/weather/sydney, australia")
        upstream.assert_not_called()

    def test_units_are_cached_separately(self):
        self.get("/weather/Sydney,Australia")
        _, upstream = self.get("/weather/Sydney,Australia?unit=us")
        upstream.assert_called_once()

    def test_missing_country_returns_400(self):
        response, upstream = self.get("/weather/Sydney")
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.get_json())
        upstream.assert_not_called()

    def test_bad_unit_returns_400(self):
        response, upstream = self.get("/weather/Sydney,Australia?unit=kelvin")
        self.assertEqual(response.status_code, 400)
        upstream.assert_not_called()

    def test_unknown_location_returns_404(self):
        response, _ = self.get("/weather/Nowhere,Land", status=400, body=b"Bad API Request")
        self.assertEqual(response.status_code, 404)

    def test_upstream_failure_returns_502_and_logs_the_details(self):
        with self.assertLogs(self.app.logger, level="ERROR") as logs:
            response, _ = self.get("/weather/Sydney,Australia", status=401, body=b"Invalid API key")
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("Invalid API key", response.get_data(as_text=True))
        self.assertIn("Invalid API key", logs.output[0])

    def test_upstream_timeout_returns_502(self):
        with (
            mock.patch("weather_api.requests.get", side_effect=requests.exceptions.Timeout()),
            self.assertLogs(self.app.logger, level="ERROR"),
        ):
            response = self.client.get("/weather/Sydney,Australia")
        self.assertEqual(response.status_code, 502)

    def test_errors_are_not_cached(self):
        with self.assertLogs(self.app.logger, level="ERROR"):
            self.get("/weather/Sydney,Australia", status=500, body=b"Server error")
        response, upstream = self.get("/weather/Sydney,Australia")
        self.assertEqual(response.status_code, 200)
        upstream.assert_called_once()

    def test_eleventh_request_in_a_minute_returns_429(self):
        for _ in range(10):
            response, _ = self.get("/weather/Sydney,Australia")
            self.assertEqual(response.status_code, 200)
        response, _ = self.get("/weather/Sydney,Australia")
        self.assertEqual(response.status_code, 429)
        self.assertIn("error", response.get_json())


class BrokenCache:
    """A cache whose server is down: every call fails like an unreachable Redis."""

    def get(self, key):
        raise redis.RedisError("Connection refused")

    def set(self, key, value, ex=None):
        raise redis.RedisError("Connection refused")


class CacheFailureTest(unittest.TestCase):
    def test_weather_is_still_returned_when_the_cache_fails(self):
        with mock.patch.dict(os.environ, {"API_KEY": "test-key"}):
            app = create_app(cache=BrokenCache(), limiter_storage_uri="memory://")
        with (
            mock.patch("weather_api.requests.get", return_value=upstream_response(200, GOOD_BODY)),
            self.assertLogs(app.logger, level="ERROR"),
        ):
            response = app.test_client().get("/weather/Sydney,Australia")
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
