import json
import unittest
from unittest import mock

import requests

from weather_api import (
    InvalidInputError,
    LocationNotFoundError,
    WeatherAPIError,
    fetch_weather_data,
    validate_location,
    validate_unit_group,
)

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


def upstream_response(status, body):
    response = requests.Response()
    response.status_code = status
    response._content = body
    return response


class ValidationTest(unittest.TestCase):
    def test_accepts_city_and_country(self):
        validate_location("Sydney, Australia")
        validate_unit_group("metric")
        validate_unit_group("us")

    def test_rejects_location_without_city_or_country(self):
        for location in ["", "   ", "Sydney", "Sydney,", ",Australia"]:
            with self.subTest(location=location), self.assertRaises(InvalidInputError):
                validate_location(location)

    def test_rejects_unknown_unit(self):
        for unit in ["", "kelvin", "US"]:
            with self.subTest(unit=unit), self.assertRaises(InvalidInputError):
                validate_unit_group(unit)


class FetchWeatherDataTest(unittest.TestCase):
    def fetch(self, location="Sydney,Australia", **upstream):
        """Call fetch_weather_data with Visual Crossing faked; return (result, upstream mock)."""
        upstream = upstream or {"return_value": upstream_response(200, GOOD_BODY)}
        with mock.patch("weather_api.requests.get", **upstream) as get:
            return fetch_weather_data(api_key="test-key", location=location, unit_group="metric"), get

    def test_returns_the_five_fields(self):
        weather, _ = self.fetch()
        self.assertEqual(
            weather,
            {"datetime": "12:00:00", "temperature": 20.0, "humidity": 50.0, "windspeed": 5.0, "conditions": "Clear"},
        )

    def test_upstream_400_means_location_not_found(self):
        with self.assertRaises(LocationNotFoundError):
            self.fetch(return_value=upstream_response(400, b"Bad API Request"))

    def test_other_upstream_failures_raise_weather_api_error(self):
        cases = {
            "401": {"return_value": upstream_response(401, b"Invalid API key")},
            "timeout": {"side_effect": requests.exceptions.Timeout()},
            "body not JSON": {"return_value": upstream_response(200, b"oops")},
            "currentConditions missing": {"return_value": upstream_response(200, b'{"days": []}')},
            "currentConditions null": {"return_value": upstream_response(200, b'{"currentConditions": null}')},
            "body is a list": {"return_value": upstream_response(200, b"[1, 2]")},
        }
        for name, upstream in cases.items():
            with self.subTest(name), self.assertRaises(WeatherAPIError):
                self.fetch(**upstream)

    def test_location_is_escaped_in_the_url(self):
        _, get = self.fetch(location="sydney,australia?unitGroup=base&x=")
        url = get.call_args.args[0]
        self.assertTrue(url.endswith("/sydney,australia%3FunitGroup%3Dbase%26x%3D"))


if __name__ == "__main__":
    unittest.main()
