import unittest
from datetime import date, timedelta
from xml.etree import ElementTree
from feed import OWNER, timeline, week


def event(kind, **payload):
    return {"public": True, "actor": {"login": OWNER}, "repo": {"name": OWNER + "/example"},
            "created_at": "2026-12-25T10:00:00Z", "type": kind + "Event", "payload": payload}


class FeedTests(unittest.TestCase):
    def test_public_and_personal_only(self):
        item = event("Watch")
        rows = [dict(item, public=False), dict(item, actor={"login":"github-actions[bot]"}),
                dict(item, repo={"name":"https://example.org/redirect"})]
        self.assertNotIn("<tr>", timeline(rows, []))

    def test_deduplicate_and_link(self):
        sha = "a"*40
        commit = ("2026-12-25T09:00:00Z", OWNER + "/example", "Committed", "Add keyboard controls", "/commit/" + sha)
        rows = [event("Push", head="b"*40), event("Push", head=sha)]
        rows[0]["created_at"] = "2026-12-25T08:00:00Z"
        html = timeline(rows, [commit])
        self.assertEqual(html.count("/commit/"), 1)
        self.assertIn(sha, html)
        self.assertIn("Add keyboard controls", html)

    def test_context_and_escaping(self):
        pr = {"number": 73, "merged": True, "title": "<img src=x> @user"}
        html = timeline([event("PullRequest", action="closed", pull_request=pr),
                         event("IssueComment", issue={"number": 28}), event("Watch"),
                         event("Release", release={"tag_name":"v1.0"}), event("Public")], [])
        for token in ("Merged", "/pull/73", "/issues/28", "Starred", "/releases/tag/v1.0", "Published"):
            self.assertIn(token, html)
        self.assertNotIn("<img", html)
        self.assertNotIn("@user", html)

    def test_empty_week(self):
        svg = week([(date(2026, 1, 1) + timedelta(days=i), 0) for i in range(7)])
        ElementTree.fromstring(svg)
        self.assertIn("0 active days", svg)
