# Weather API

A small web API that returns the current weather for a city as JSON. It keeps no weather data of its own: it fetches the data from the [Visual Crossing Weather API](https://www.visualcrossing.com/weather-api), returns a few fields from it, caches each result in Redis, and limits how often each client can call it. Built for the [Weather API](https://roadmap.sh/projects/weather-api-wrapper-service) project on roadmap.sh.

Written in Python with Flask, `requests`, Redis and Flask-Limiter.

**Status:** every part of the brief is built and covered by automated tests.

## Requirements

- Python 3.10 or newer (`python3 --version` to check)
- A Visual Crossing API key. A free account is enough.
- A Redis server. Docker is a quick way to run one.

## Setup

From this folder, install the packages:

```bash
python3 -m pip install -r requirements.txt
```

Start Redis, for example with Docker:

```bash
docker run -d --name weather-redis -p 6379:6379 redis:8
```

Then create a file named `.env` in this folder that holds your key and the address of the Redis server:

```text
API_KEY=your-visual-crossing-key
REDIS_URL=redis://localhost:6379/0
```

`.env` is ignored by git, so the key stays out of the repository. The server does not start if either value is missing.

## Run

```bash
flask --app app run --port 8000
```

The API is then available at `http://127.0.0.1:8000`. This is Flask's development server, which is meant for local use only.

## Endpoint

```text
GET /weather/<location>?unit=<unit>
```

| Part | Value |
| --- | --- |
| `<location>` | A city and a country separated by a comma, such as `Sydney,Australia`. Both are required. |
| `unit` | Optional. `metric` (the default) or `us`, in upper or lower case. |

The response is a JSON object with these fields:

| Field | Meaning | `metric` | `us` |
| --- | --- | --- | --- |
| `datetime` | Local time of the observation at the location, as `HH:MM:SS` | | |
| `temperature` | Air temperature | °C | °F |
| `humidity` | Relative humidity | % | % |
| `windspeed` | Wind speed | km/h | mph |
| `conditions` | Short description, such as `Overcast` | | |

Visual Crossing matches locations loosely, so a misspelt or invented name can still return the weather for the closest place it finds.

## Example

```text
$ curl "http://127.0.0.1:8000/weather/Sydney,Australia"
{"conditions":"Overcast","datetime":"20:18:00","humidity":53.5,"temperature":18.4,"windspeed":9.8}

$ curl "http://127.0.0.1:8000/weather/New%20York,USA?unit=us"
{"conditions":"Overcast","datetime":"04:30:00","humidity":95.4,"temperature":61.0,"windspeed":7.1}
```

Weather Data Provided by [Visual Crossing](https://www.visualcrossing.com/).

## Caching

Each successful result is saved in Redis, so a repeated request is answered from the cache and does not call Visual Crossing again.

- **Key:** `weather:<unit>:<location>`, with the location in lowercase and without spaces around the comma. `Sydney, Australia` and `sydney,australia` therefore share one entry, and `metric` and `us` results are kept apart.
- **Expiry:** Redis deletes each entry after 30 minutes (`CACHE_TTL_SECONDS` in `app.py`). The next request for that location fetches fresh data.
- **Errors** are not cached.

The cache only speeds things up. If Redis cannot be reached, or an entry cannot be read, the API logs the failure and fetches the data from Visual Crossing instead.

To look at the cache:

```text
$ docker exec -it weather-redis redis-cli
127.0.0.1:6379> KEYS weather:*
1) "weather:metric:sydney,australia"
127.0.0.1:6379> TTL weather:metric:sydney,australia
```

`TTL` prints the number of seconds before the entry expires.

## Rate limiting

Each client may call `/weather` 10 times per minute. Clients are told apart by their IP address. Cached answers count too.

The 11th request within a minute gets status 429:

```text
$ curl -i "http://127.0.0.1:8000/weather/Sydney,Australia"
HTTP/1.1 429 TOO MANY REQUESTS
Content-Type: application/json
X-RateLimit-Limit: 10
X-RateLimit-Remaining: 0
Retry-After: 60

{"error":"Too many requests: 10 per 1 minute. Try again later."}
```

The output is shortened here. Every response carries the `X-RateLimit-*` headers, so a client can see how many requests it has left.

The counts are kept in the same Redis server as the cache. If Redis cannot be reached, the API keeps counting in its own memory until Redis is back. Those counts are lost when the server restarts.

The limit is set in `app.py`, in `@limiter.limit("10 per minute")`. Behind a proxy or a load balancer, every client would share the proxy's IP address and so share one limit; this API is meant to run directly.

## Errors

An error is a JSON object with one `error` field. The HTTP status says what went wrong.

| Status | When | Example body |
| --- | --- | --- |
| 400 | The location has no city or no country, or the unit is not `metric` or `us` | `{"error":"Not a valid country."}` |
| 404 | Visual Crossing cannot find the location | `{"error":"Location not found: zzzzqqqq,xxxx"}` |
| 429 | The client made more than 10 requests in one minute | `{"error":"Too many requests: 10 per 1 minute. Try again later."}` |
| 502 | Visual Crossing cannot be reached, or it answers with an error | `{"error":"Weather service is unavailable. Try again later."}` |

```text
$ curl -i "http://127.0.0.1:8000/weather/Sydney,Australia?unit=kelvin"
HTTP/1.1 400 BAD REQUEST
Content-Type: application/json

{"error":"Not a valid unit group"}
```

The output is shortened here to the status line, the content type and the body. For a 502, the reason is written to the server's log and not sent to the client.

## Project structure

```text
app.py               Flask app: the /weather route, the cache, the rate limit, and the HTTP status for each failure
weather_api.py       Checks the location and the unit, calls Visual Crossing and picks the fields to return
test_app.py          Tests for the /weather route: responses, caching, errors and the rate limit
test_weather_api.py  Tests for input checks and the Visual Crossing call
requirements.txt     The packages the project needs, with pinned versions
```

Run the tests from this folder, after installing the packages:

```bash
python3 -m unittest -v
```

The tests replace Visual Crossing and Redis with stand-ins, so they need no API key, no network and no Redis server.
