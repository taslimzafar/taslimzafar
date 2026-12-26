"""Build a small, public-only activity feed. Never render untrusted HTML or external URLs."""
from datetime import datetime
from html import escape
from urllib.error import HTTPError
from urllib.parse import quote
import json
import re

OWNER = "taslimzafar"
API = "https://api.github.com"
NAMES = {
    "twinwake": "Twinwake", "pocket-city-rush": "Pocket City Rush",
    "AgriFarm-CropDiseas-Detection": "AgriFarm", "RAG_Based_DocumentAnalyser": "DocuRAG",
    "Question-Paper-Generator": "PaperForge Studio", "Enterprise-Ai-Assistant": "Enterprise AI Assistant",
    "newsahayakx": "Sahayak", "E-commerce": "Shahid Collection", "Taslimportfolio": "Portfolio",
    "Sushi-Restaurant": "Sushi Restaurant", OWNER: "GitHub profile",
}
SLUG = re.compile(r"[a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+")
SHA = re.compile(r"[0-9a-f]{40}")


def label(repo):
    owner, name = repo.split("/")
    return NAMES.get(name, name) if owner.lower() == OWNER else repo


def clean(value):
    # Keep titles as plain text and suppress mentions, markdown and bidi controls.
    line = str(value or "").split("\n")[0]
    line = " ".join("".join(c for c in line if c.isprintable()).split())
    line = line if len(line) <= 88 else line[:85].rsplit(" ", 1)[0] + "…"
    return re.sub(r'([\\@#|*_\x60~\[\]])', lambda m: f"&#{ord(m[1])};", escape(line))


def event_row(event):
    if event.get("public") is not True or event.get("actor", {}).get("login", "").lower() != OWNER:
        return
    repo = event.get("repo", {}).get("name", "")
    if not SLUG.fullmatch(repo) or repo.split("/")[1] in (".", ".."):
        return
    kind = event["type"]
    data = event.get("payload") or {}
    action = data.get("action", "")
    pr = data.get("pull_request") or {}
    issue = data.get("issue") or {}
    when = event["created_at"]
    short, detail, path = "Updated", "Public repository activity", ""
    if kind == "PushEvent":
        sha = data.get("head") or ""
        if not SHA.fullmatch(sha) or not sha.strip("0"):
            return
        branch = (data.get("ref") or "").removeprefix("refs/heads/")
        short, detail, path = "Pushed", "Updated " + (branch or "code"), "/commit/" + sha
    elif kind in ("IssuesEvent", "PullRequestEvent", "IssueCommentEvent",
                  "PullRequestReviewEvent", "PullRequestReviewCommentEvent"):
        is_pr = bool(pr or issue.get("pull_request") or kind.startswith("PullRequest"))
        item = pr or issue
        num = item.get("number") or data.get("number")
        if not isinstance(num, int):
            return
        path = ("/pull/" if is_pr else "/issues/") + str(num)
        target = ("PR" if is_pr else "Issue") + f" #{num}"
        short = {"opened":"Opened","closed":"Closed","reopened":"Reopened","edited":"Edited"}.get(action, "Updated")
        if kind.endswith("CommentEvent"):
            short = "Commented"
        elif kind == "PullRequestReviewEvent":
            short = "Reviewed"
        elif action == "closed" and (pr.get("merged") or pr.get("merged_at")):
            short = "Merged"
        detail = target + (" · " + item["title"] if item.get("title") else "")
    elif kind == "WatchEvent":
        short, detail = "Starred", "Saved a repository"
    elif kind == "PublicEvent":
        short, detail = "Published", "Made the repository public"
    elif kind == "ReleaseEvent":
        release = data.get("release") or {}
        tag = release.get("tag_name") or ""
        short, detail = "Released", release.get("name") or tag or "Published a release"
        path = "/releases" + ("/tag/" + quote(tag, safe="") if tag and tag not in (".","..") else "")
    elif kind == "ForkEvent":
        fork = (data.get("forkee") or {}).get("full_name", "")
        short, detail = "Forked", "Created a repository fork"
        if SLUG.fullmatch(fork) and fork.startswith(OWNER + "/"):
            detail, repo = "Forked from " + repo, fork
    elif kind in ("CreateEvent", "DeleteEvent"):
        short = "Created" if kind == "CreateEvent" else "Deleted"
        detail = (data.get("ref_type") or "repository").capitalize()
        if data.get("ref"):
            detail += " · " + data["ref"]
    else:
        detail = {"GollumEvent":"Edited the wiki", "MemberEvent":"Updated collaborators",
                  "CommitCommentEvent":"Commented on a commit", "DiscussionEvent":"Updated a discussion",
                  "DiscussionCommentEvent":"Commented on a discussion"}.get(kind, "Public repository activity")
    return when, repo, short, detail, path


def timeline(events, commits, limit=6):
    rows = []
    known = {r[4]: r for r in commits}
    for event in events:
        row = event_row(event)
        if not row:
            continue
        when, repo, short, detail, path = row
        if short == "Pushed" and path in known and known[path][1] == repo:
            detail = known[path][3]
        rows.append((when, repo, short, detail, path))
    rows.extend(commits)
    seen, result = set(), []
    for when, repo, action, detail, path in sorted(rows, key=lambda r:r[0], reverse=True):
        if action in ("Pushed", "Committed"):
            # One entry for a burst of pushes to the same project on the same UTC day.
            key = (repo, "code", when[:10])
        else:
            key = (repo, action, detail, path, when[:10])
        if key in seen or (path.startswith("/commit/") and (repo, path) in seen):
            continue
        seen.update((key, (repo, path)))
        stamp = datetime.fromisoformat(when.replace("Z", "+00:00"))
        url = f"https://github.com/{repo}"
        result.append(
            f'<tr><td valign="top"><sub>{stamp:%d}&nbsp;{stamp:%b}</sub><br/>'
            f'<a href="{url}{path}"><strong>{action}</strong></a></td>'
            f'<td><strong><a href="{url}">{clean(label(repo))}</a></strong>'
            f'<br/>{clean(detail)}</td></tr>')
        if len(result) == limit:
            break
    if not result:
        return "No recent public activity. [Browse my work](https://github.com/taslimzafar?tab=repositories)"
    return ('<table>\n<tr><th align="left">Date (UTC)</th><th width="900" align="left">Recent public activity</th></tr>\n'
            + "\n".join(result) + "\n</table>")


def activity(get, repos):
    events = json.loads(get(f"{API}/users/{OWNER}/events/public?per_page=100"))
    if not isinstance(events, list):
        raise ValueError("Invalid public events response")
    commits = []
    for repo in repos[:3]:
        full = repo["full_name"]
        if not SLUG.fullmatch(full) or not full.startswith(OWNER + "/") or repo["private"]:
            continue
        try:
            data = json.loads(get(f"{API}/repos/{full}/commits?author={OWNER}&per_page=1"))
        except HTTPError as error:
            if error.code in (404, 409):
                continue
            raise
        if not data:
            continue
        head = data[0]
        if (head.get("author") or {}).get("login") != OWNER or not SHA.fullmatch(head["sha"]):
            continue
        commit = head["commit"]
        commits.append((commit["committer"]["date"], full, "Committed",
                        commit["message"].split("\n")[0] or "Updated code", "/commit/" + head["sha"]))
    return timeline(events, commits)


def week(days):
    recent = days[-7:]
    counts = [n for _, n in recent]
    total = sum(counts)
    active = sum(bool(n) for n in counts)
    peak = max(1, *counts)
    s = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 192" font-family="Arial,Helvetica,sans-serif" fill="#f4faff">',
         f'<title>Last 7 days · {total} contributions · {active} active days</title>',
         '<rect width="760" height="192" rx="20" fill="#0b1829"/>',
         '<text x="26" y="39" font-size="20" font-weight="bold" letter-spacing="2" fill="#83f2d6">LAST 7 DAYS</text>',
         f'<text x="24" y="103" font-size="60" font-weight="bold">{total}</text>',
         f'<text x="26" y="132" font-size="22">{"contribution" if total == 1 else "contributions"}</text>',
         f'<text x="26" y="166" font-size="21" fill="#a9c3db">{active} active {"day" if active == 1 else "days"}</text>',
         '<path d="M227 25V167" stroke="#29415a"/>']
    for i, (d, n) in enumerate(recent):
        x = 277 + i * 72
        h = round(87*n/peak) if n else 0
        color = "#78f4d4" if n == peak else "#7ebbff"
        s.append(f'<rect x="{x-16}" y="49" width="32" height="87" rx="7" fill="#1e3450"/>')
        if n:
            h = max(7, h)
            s.append(f'<rect x="{x-16}" y="{136-h}" width="32" height="{h}" rx="5" fill="{color}"/>')
        s.append(f'<text x="{x}" y="36" text-anchor="middle" font-size="22" font-weight="bold">{n}</text>'
                 f'<text x="{x}" y="166" text-anchor="middle" font-size="20" fill="#c2d6ec">{d:%a}</text>')
    return "".join(s) + "</svg>\n"
