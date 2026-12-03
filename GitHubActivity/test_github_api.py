import io
import unittest
from http.client import IncompleteRead
from unittest import mock
from urllib.error import HTTPError, URLError

from github_api import GitHubError, fetch_events


class FakeAPIResponse(io.BytesIO):
    status = 200
    reason = "OK"


def http_error(code, headers=None):
    return HTTPError("https://api.github.com", code, "Some reason", headers or {}, None)


class FetchEventsTests(unittest.TestCase):
    def test_failures_become_github_error(self):
        rate_limited = {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1796228835"}
        cases = [
            (http_error(404), "not found"),
            (http_error(403, rate_limited), r"rate limit.*\d\d:\d\d"),
            (http_error(429), "rate limit"),
            (http_error(403), "forbidden"),
            (http_error(500), "500"),
            (URLError("down"), "Network error"),
            (TimeoutError(), "timed out"),
            (IncompleteRead(b""), "interrupted"),
            (ConnectionResetError(), "interrupted"),
        ]
        for error, message in cases:
            with self.subTest(message), mock.patch("github_api.urlopen", side_effect=error):
                with self.assertRaisesRegex(GitHubError, message):
                    fetch_events("octocat")

    def test_returns_the_events_of_the_requested_user(self):
        response = FakeAPIResponse(b'[{"type": "WatchEvent"}]')
        with mock.patch("github_api.urlopen", return_value=response) as urlopen:
            events = fetch_events("octocat")

        self.assertEqual(events, [{"type": "WatchEvent"}])
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.github.com/users/octocat/events/public")

    def test_rejects_a_response_that_is_not_a_json_list(self):
        for body in (b"<html>", b"{}"):
            with self.subTest(body), mock.patch("github_api.urlopen", return_value=FakeAPIResponse(body)):
                with self.assertRaisesRegex(GitHubError, "Invalid response"):
                    fetch_events("octocat")
