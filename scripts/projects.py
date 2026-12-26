"""Discover original public projects, including repositories GitHub has not classified yet."""
import json

from feed import API, OWNER, SLUG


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
