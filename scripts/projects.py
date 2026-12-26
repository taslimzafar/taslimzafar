"""Discover original public projects, including repositories GitHub has not classified yet."""
import json
import re
from html import escape

from feed import API, OWNER, SLUG, clean, label


# Existing coursework, notebook exercises and placeholders, identified by immutable
# IDs so a different project reusing one of those names can still be discovered.
EXCLUDED = {
    890742275, 1156038651, 1161508039,  # FSD, Fsd-Training, fsd6_sem2026
    1064203374, 1426087343,             # project1, python-practice
    1230782930, 1341178878,             # Travel_Pal, AgenticAi
}


def discover(get):
    repos = {}
    page = 1
    while True:
        # Sort by creation time so code pushes do not move entries between pages.
        url = (f"{API}/users/{OWNER}/repos?type=owner&sort=created&direction=desc"
               f"&per_page=100&page={page}")
        batch = json.loads(get(url))
        if not isinstance(batch, list):
            raise ValueError("Invalid public repository list")
        for repo in batch:
            name = repo["name"]
            if (repo["private"] is not False or repo["fork"] or repo["archived"]
                    or repo.get("disabled") or repo["id"] in EXCLUDED
                    or name.lower() in (OWNER, ".github", ".", "..")
                    or not SLUG.fullmatch(repo["full_name"])
                    or repo["full_name"] != f"{OWNER}/{name}"):
                continue
            repos[repo["id"]] = repo
        if len(batch) < 100:
            break
        page += 1
    if not repos:
        raise ValueError("No public projects returned")
    return sorted(repos.values(), key=lambda r: (r["created_at"], r["id"]), reverse=True)


def link(repo):
    full = repo["full_name"]
    return f'<a href="https://github.com/{full}">{escape(label(full))}</a>'


def directory(repos):
    lines = ["<details>", f"<summary><strong>Browse all {len(repos)} projects</strong> · Newest first</summary>",
             "", "<table>", '<tr><th align="left" width="600">Project</th>'
             '<th align="left" width="240">Main language</th></tr>']
    for repo in repos:
        language = escape(repo.get("language") or "—")
        lines.append(f'<tr><td>{link(repo)}</td><td>{language}</td></tr>')
    return "\n".join(lines + ["</table>", "", "</details>"])


def fill(text, section, content):
    start, end = f"<!-- {section} -->", f"<!-- /{section} -->"
    before, rest = text.split(start)
    _, after = rest.split(end)
    body = "\n\n" + content + "\n\n" if content else "\n"
    return before + start + body + end + after


def render_projects(text, repos):
    # Only hand-written project cards count as features. Never let yesterday's
    # generated links hide today's discoveries or count recent activity as a card.
    text = fill(fill(text, "new-projects", ""), "project-directory", "")
    selected = text.split("## Selected work\n", 1)[1].split("## Tools and interests\n", 1)[0]
    featured = set(re.findall(r'href="https://github.com/([\w.-]+/[\w.-]+)/?"', selected))
    additions = [r for r in repos if r["full_name"] not in featured][:3]
    cards = []
    if additions:
        cards = ["### More recent projects", ""]
        for r in additions:
            info = " · ".join(clean(v) for v in (r.get("language"), r.get("description")) if v)
            detail = "<br/>" + info if info else ""
            cards.append(f'<p><strong>{link(r)}</strong>{detail}</p>')
    text = fill(text, "new-projects", "\n".join(cards))
    return fill(text, "project-directory", directory(repos))
