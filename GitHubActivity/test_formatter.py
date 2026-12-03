import unittest

from formatter import describe


def make_event(event_type, payload):
    return {"type": event_type, "repo": {"name": "owner/repo"}, "payload": payload}


class DescribeTest(unittest.TestCase):
    def test_describes_each_event(self):
        cases = [
            ("WatchEvent", {"action": "started"}, "Starred owner/repo"),
            ("PushEvent", {"ref": "refs/heads/feat/x"}, "Pushed to owner/repo (feat/x)"),
            ("PullRequestEvent", {"action": "merged", "number": 3}, "Merged pull request #3 in owner/repo"),
            ("IssuesEvent", {"action": "closed", "issue": {"number": 12}}, "Closed issue #12 in owner/repo"),
            ("IssueCommentEvent", {"issue": {"number": 12}}, "Commented on issue #12 in owner/repo"),
            (
                "IssueCommentEvent",
                {"issue": {"number": 12, "pull_request": {}}},
                "Commented on pull request #12 in owner/repo",
            ),
            ("CreateEvent", {"ref_type": "branch", "ref": "dev"}, "Created branch dev in owner/repo"),
            ("CreateEvent", {"ref_type": "repository", "ref": None}, "Created repository owner/repo"),
            ("DeleteEvent", {"ref_type": "tag", "ref": "v1.0"}, "Deleted tag v1.0 in owner/repo"),
            ("ReleaseEvent", {"action": "published"}, "Release in owner/repo"),
        ]

        for event_type, payload, expected in cases:
            with self.subTest(expected):
                self.assertEqual(describe(make_event(event_type, payload)), expected)

    def test_null_payload_still_names_the_repo(self):
        event_types = [
            "PushEvent",
            "PullRequestEvent",
            "IssuesEvent",
            "IssueCommentEvent",
            "CreateEvent",
            "DeleteEvent",
        ]

        for event_type in event_types:
            with self.subTest(event_type):
                self.assertIn("owner/repo", describe(make_event(event_type, None)))


if __name__ == "__main__":
    unittest.main()
