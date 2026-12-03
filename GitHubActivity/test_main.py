import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock
from urllib.error import URLError

from main import main
from test_github_api import FakeAPIResponse


def run(args, **fake):
    out, err = io.StringIO(), io.StringIO()
    with mock.patch("github_api.urlopen", **fake) as urlopen:
        with redirect_stdout(out), redirect_stderr(err):
            status = main(args)
    return status, out.getvalue(), err.getvalue(), urlopen


class MainTests(unittest.TestCase):
    def test_bad_arguments_fail_without_calling_github(self):
        bad_arguments = [
            [],
            ["one", "two"],
            ["-bad"],
            ["bad-"],
            ["dou--ble"],
            ["../x"],
            ["a" * 40],
        ]

        for args in bad_arguments:
            with self.subTest(args):
                status, out, err, urlopen = run(args)
                self.assertEqual(status, 1)
                self.assertEqual(out, "")
                self.assertIn("Error:", err)
                urlopen.assert_not_called()

    def test_accepts_the_longest_username(self):
        status, _, _, _ = run(["a" * 39], return_value=FakeAPIResponse(b"[]"))
        self.assertEqual(status, 0)

    def test_prints_one_line_per_event(self):
        body = b'[{"type": "WatchEvent", "repo": {"name": "owner/repo"}, "payload": {}}]'
        status, out, _, _ = run(["octocat"], return_value=FakeAPIResponse(body))
        self.assertEqual(status, 0)
        self.assertEqual(out, "- Starred owner/repo\n")

    def test_no_activity_is_not_an_error(self):
        status, out, _, _ = run(["octocat"], return_value=FakeAPIResponse(b"[]"))
        self.assertEqual(status, 0)
        self.assertIn("No recent public activity", out)

    def test_github_failure_goes_to_stderr(self):
        status, out, err, _ = run(["octocat"], side_effect=URLError("down"))
        self.assertEqual(status, 1)
        self.assertEqual(out, "")
        self.assertIn("Error:", err)
