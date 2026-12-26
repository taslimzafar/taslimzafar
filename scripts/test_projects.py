import json
import unittest
from unittest.mock import Mock

from projects import OWNER, discover, render_projects

TEMPLATE = f"""## Selected work
<a href="https://github.com/{OWNER}/twinwake">Twinwake</a>
<!-- new-projects -->
<!-- /new-projects -->
<!-- project-directory -->
<!-- /project-directory -->
## Tools and interests
"""


def repo(number, **overrides):
    name = overrides.pop("name", f"sample-{number}")
    return dict({"id": number, "name": name, "full_name": f"{OWNER}/{name}",
                 "created_at": "2026-12-01T09:00:00Z", "private": False, "archived": False,
                 "language": None, "size": 0, "fork": False}, **overrides)


class ProjectTests(unittest.TestCase):
    def test_public_originals_even_before_first_push(self):
        rows = [repo(1), repo(2, private=True), repo(3, fork=True), repo(4, archived=True),
                repo(5, name=OWNER), repo(6, full_name="someone/else"), repo(7, disabled=True)]
        self.assertEqual(discover(lambda url: json.dumps(rows)), [repo(1)])

    def test_follow_pages_and_deduplicate(self):
        fetch = Mock(side_effect=[json.dumps([repo(i) for i in range(100)]),
                                  json.dumps([repo(99), repo(100)])])
        items = discover(fetch)
        self.assertEqual(len(items), 101)
        self.assertIn("page=2", fetch.call_args.args[0])
        self.assertEqual(items[0]["id"], 100)

    def test_new_projects_roll_into_directory_without_losing_features(self):
        game = repo(1, name="twinwake")
        text = render_projects(TEMPLATE, [game])
        original = text
        for n in range(2, 7):
            repos = [repo(i) for i in range(n, 1, -1)] + [game]
            text = render_projects(text, repos)
            self.assertEqual(render_projects(text, repos), text)
        highlights, directory = text.split("<!-- project-directory -->")
        self.assertIn("sample-6", highlights)
        self.assertNotIn("sample-2", highlights)
        self.assertIn("sample-2", directory)
        self.assertEqual(highlights.count("twinwake"), 1)
        self.assertEqual(directory.count("<tr><td>"), 6)
        self.assertEqual(render_projects(text, [game]), original)

    def test_descriptions_cannot_inject_markup_or_change_markers(self):
        item = repo(1, description='</p><img src="bad"><!-- /new-projects -->', language="C++")
        text = render_projects(TEMPLATE, [item])
        self.assertNotIn("<img", text)
        self.assertEqual(render_projects(text, [item]), text)

    def test_missing_markers_fail_closed(self):
        with self.assertRaises(ValueError):
            render_projects("## Selected work", [repo(1)])
