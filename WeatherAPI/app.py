import json
import os
from typing import Any, Protocol

import redis
from dotenv import load_dotenv
from flask import Flask, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from weather_api import InvalidInputError, LocationNotFoundError, WeatherAPIError, fetch_weather_data

CACHE_TTL_SECONDS = 30 * 60


class Cache(Protocol):
    """Interface defining what the app needs from a cache backend."""

    def get(self, key: str, /) -> object: ...

    def set(self, key: str, value: str, /, ex: int | None = None) -> object: ...


def create_redis_cache(redis_url: str) -> Cache:
    """Create a real Redis client matching the Cache protocol."""
    return redis.Redis.from_url(redis_url, decode_responses=True)


def read_cache(cache: Cache, key: str, logger: Any) -> dict | None:
    try:
        raw = cache.get(key)
        if not isinstance(raw, str):
            return None
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except (redis.RedisError, ValueError) as e:
        logger.error(f"Cache read failed for {key}: {e}")
        return None


def write_cache(
    cache: Cache,
    key: str,
    payload: dict[str, Any],
    ttl_seconds: int,
    logger: Any,
) -> None:
    """JSON-encode and write a payload with a TTL, logging errors without failing."""
    try:
        cache.set(key, json.dumps(payload), ex=ttl_seconds)
    except redis.RedisError as err:
        logger.error(f"Cache write failed for {key}: {err}")


def create_app(cache: Cache | None = None, limiter_storage_uri: str | None = None) -> Flask:
    load_dotenv()
    api_key = os.getenv("API_KEY")
    if not api_key:
        raise RuntimeError("API_KEY is missing. Check your .env file.")
    if cache is None or limiter_storage_uri is None:
        redis_url = os.getenv("REDIS_URL")
        if not redis_url:
            raise RuntimeError("REDIS_URL is missing. Check your .env file.")
        if cache is None:
            cache = create_redis_cache(redis_url)

        limiter_storage_uri = limiter_storage_uri or redis_url

    app = Flask(__name__)

    limiter = Limiter(
        get_remote_address,
        app=app,
        storage_uri=limiter_storage_uri,
        headers_enabled=True,
        swallow_errors=True,
        in_memory_fallback_enabled=True,
    )

    @app.get("/weather/<location>")
    @limiter.limit("10 per minute")
    def get_weather(location: str):
        unit_group = request.args.get("unit", "metric").strip().lower()
        location_cleaned = ",".join(part.strip().lower() for part in location.split(","))
        key = f"weather:{unit_group}:{location_cleaned}"

        weather = read_cache(cache, key, app.logger)
        if weather is not None:
            return weather

        weather = fetch_weather_data(api_key=api_key, location=location_cleaned, unit_group=unit_group)
        write_cache(cache=cache, key=key, payload=weather, ttl_seconds=CACHE_TTL_SECONDS, logger=app.logger)

        return weather

    @app.errorhandler(InvalidInputError)
    def invalid_input(e):
        return {"error": str(e)}, 400

    @app.errorhandler(LocationNotFoundError)
    def location_not_found(e):
        return {"error": str(e)}, 404

    @app.errorhandler(WeatherAPIError)
    def weather_service_failed(e):
        app.logger.error(f"Weather service failure: {e}")
        return {"error": "Weather service is unavailable. Try again later."}, 502

    @app.errorhandler(429)
    def rate_limited(e):
        return {"error": f"Too many requests: {e.description}. Try again later."}, 429

    return app
