from __future__ import annotations

from urllib.parse import quote

import requests
from requests.exceptions import RequestException

BASE_URL = "https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline"
ELEMENTS = ["datetime", "temp", "humidity", "windspeed", "conditions"]
UNIT_GROUPS = ["us", "metric"]


class WeatherAPIError(Exception):
    pass


class LocationNotFoundError(WeatherAPIError):
    pass


class InvalidInputError(ValueError):
    pass


def _parse_api_response(data) -> dict:
    current_conditions = data.get("currentConditions") if isinstance(data, dict) else None

    if not isinstance(current_conditions, dict):
        raise WeatherAPIError("Unexpected response from the weather service.")

    return {
        "datetime": current_conditions.get("datetime"),
        "temperature": current_conditions.get("temp"),
        "humidity": current_conditions.get("humidity"),
        "windspeed": current_conditions.get("windspeed"),
        "conditions": current_conditions.get("conditions"),
    }


def validate_location(location: str | None):
    if location is None or not location.strip():
        raise InvalidInputError("Not a valid location")
    city, _, country = location.partition(",")
    if not city.strip():
        raise InvalidInputError("Not a valid city.")
    if not country.strip():
        raise InvalidInputError("Not a valid country.")


def validate_unit_group(unit_group: str | None):
    if unit_group is None or not unit_group.strip() or unit_group not in UNIT_GROUPS:
        raise InvalidInputError("Not a valid unit group")


def fetch_weather_data(api_key: str, location: str, unit_group: str):
    validate_location(location)
    validate_unit_group(unit_group)

    host_url = f"{BASE_URL}/{quote(location, safe=',')}"

    headers = {
        "Accept": "application/json",
    }

    params = {
        "key": api_key,
        "unitGroup": unit_group,
        "include": "current",
        "elements": ",".join(ELEMENTS),
    }

    try:
        response = requests.get(host_url, params=params, headers=headers, timeout=10)
        if response.status_code == 400:
            raise LocationNotFoundError(f"Location not found: {location}")
        if not response.ok:
            raise WeatherAPIError(f"Weather service returned: {response.status_code} {response.text}")
        response_data = response.json()
        return _parse_api_response(response_data)

    except RequestException:
        raise WeatherAPIError("Could not get a valid response from the weather service.") from None
