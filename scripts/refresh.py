"""Refresh the profile from GitHub's public calendar and owner repositories."""
from datetime import date, timedelta
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree
import json
import os
import re
import time

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
OWNER = "taslimzafar"


def get(url):
    headers = {"User-Agent": "taslimzafar-profile"}
    if url.startswith("https://api.github.com/") and os.getenv("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    for delay in (2, 5, 0):
        try:
            with urlopen(Request(url, headers=headers), timeout=25) as response:
                return response.read().decode()
        except OSError:
            if not delay:
                raise
            time.sleep(delay)


def projects():
    # Only link public original repositories. Never insert untrusted descriptions.
    result = []
    page = 1
    while True:
        rows = json.loads(get(f"https://api.github.com/users/{OWNER}/repos?type=owner&per_page=100&page={page}"))
        for r in rows:
            if (not r["fork"] and not r["private"] and not r["archived"]
                    and r["language"] and r["size"] and r["name"] not in
                    {OWNER, "Travel_Pal", "fsd6_sem2026", "AgenticAi"}
                    and re.fullmatch(r"[\w.-]+", r["name"])):
                result.append(r)
        if len(rows) < 100:
            break
        page += 1
    if not result:
        raise ValueError("No public projects returned")
    return sorted(result, key=lambda r: r["pushed_at"], reverse=True)


def calendar(html):
    # Join each public calendar cell to its accessible label. Fail closed on markup changes.
    labels = dict(re.findall(r'<tool-tip\b[^>]*for="([^"]+)"[^>]*>\s*(No|[\d,]+) contributions?\b', html))
    days = {}
    for tag in re.findall(r'<td\b[^>]*data-date="[^"]+"[^>]*>', html):
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        count = labels[attrs["id"]]
        days[date.fromisoformat(attrs["data-date"])] = 0 if count == "No" else int(count.replace(",", ""))
    ordered = sorted(days)
    if len(days) < 365 or (ordered[-1] - ordered[0]).days + 1 != len(days):
        raise ValueError("Incomplete contribution calendar")
    return [(d, days[d]) for d in ordered[-365:]]


def streaks(counts):
    current = best = 0
    for n in counts:
        current = current + 1 if n else 0
        best = max(best, current)
    return current, best


def graphic(days, chase=False):
    counts = [n for d, n in days]
    current, best = streaks(counts)
    first = days[0][0] - timedelta(days=(days[0][0].weekday()+1) % 7)
    cells = {}
    for d, n in days:
        i = (d-first).days
        cells[divmod(i, 7)] = n
    height = 200 if chase else 340
    y0 = 46 if chase else 180
    route = sorted(cells, key=lambda p: (p[0], -p[1] if p[0] % 2 else p[1]))
    # Visit all active cells in column order, with right-angle turns.
    targets = [p for p in route if cells[p]]
    path = [(0, 3)]
    for x, y in targets + [(52, 3)]:
        a, b = path[-1]
        if x > a:
            path += [(i, b) for i in range(a+1, x+1)]
        if y != b:
            step = 1 if y > b else -1
            path += [(x, i) for i in range(b+step, y+step, step)]
    def xy(pt):
        return (44 + 18*pt[0], y0 + 18*pt[1])
    track = "M" + " ".join("%d,%d" % xy(p) for p in path)
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 {height}" font-family="Arial,Helvetica,sans-serif" fill="#f3f9ff">',
         f'<title>365 days ending {days[-1][0]} · {sum(counts)} contributions · {current} day streak · best {best} days</title>',
         '<rect width="100%" height="100%" rx="22" fill="#0b1627"/>',
         '<style>@media(prefers-reduced-motion:no-preference){.runner{offset-path:path("'+track+'");animation:run 21s linear infinite}'
         '@keyframes run{0%{offset-distance:0%;opacity:0}2%,94%{opacity:1}98%,100%{offset-distance:100%;opacity:0}}'
         '@keyframes eat{0%,100%{opacity:1}1%,82%{opacity:.12}}}'
         '@media(prefers-reduced-motion:reduce){.runner{display:none}}</style>']
    if not chase:
        stats = [(sum(counts), "Contributions"), (sum(bool(c) for c in counts), "Active days"),
                 (current, "Current streak"), (best, "Best streak")]
        for i,(value,label) in enumerate(stats):
            x = 38+i*244
            unit = (" day" if value == 1 else " days") if i >= 2 else ""
            s.append(f'<text x="{x}" y="61" font-weight="bold" font-size="41" fill="#82f5d6">{value}{unit}</text>'
                     f'<text x="{x}" y="94" font-size="23" fill="#c8dbec">{label}</text>')
        s.append('<path stroke="#244158" d="M36 115H988"/>')
        for i in range(1,51):
            d = first+timedelta(weeks=i)
            if d.day <= 7:
                s.append(f'<text x="{37+i*18}" y="153" font-size="18" fill="#a8c1db">{d:%b}</text>')
    else:
        s.append('<rect x="23" y="24" width="978" height="152" rx="16" fill="none" stroke="#4b79c1" stroke-width="3"/>')
        for i in range(2,52,4):
            for j in (1,4):
                x,y = xy((i,j))
                s.append(f'<path d="M{x-9} {y+9}h36v18" fill="none" stroke="#305586" stroke-linecap="round" stroke-width="4"/>')
    for pt,n in cells.items():
        x,y = xy(pt)
        color = ("#1e324b" if not n else "#3a75bb" if n<2 else "#4ab8db" if n<4 else "#76f4cd")
        if chase:
            if n:
                delay = 20.58*path.index(pt)/(len(path)-1)
                s.append(f'<circle cx="{x}" cy="{y}" r="{min(7,3+n)}" fill="#ffdc8c" style="animation:eat 21s {delay:.2f}s infinite"/>')
            else:
                s.append(f'<circle cx="{x}" cy="{y}" r="1.7" fill="#42628b"/>')
        else:
            s.append(f'<rect x="{x-7}" y="{y-7}" rx="3" width="14" height="14" fill="{color}"/>')
    if chase:
        s.append('<g class="runner"><path fill="#6af4db" d="M14 0 -9 -10 -4 0 -9 10Z"/><path fill="#ff9561" d="M-7 0 -18 -4 -16 3Z"/><circle r="3" fill="#102235"/></g>')
        for i in range(2):
            s.append(f'<g class="runner" style="animation-delay:{1+i*.7}s"><path fill="{["#fe8394","#b199ff"][i]}" d="M0 -8 8 0 0 8 -8 0Z"/><circle r="3" fill="#182440"/></g>')
    else:
        for i in reversed(range(10)):
            s.append(f'<circle class="runner" style="animation-delay:{i*.12}s" r="{8-i*.42:.1f}" fill="{["#f5fff9","#7fffd9","#48b9da","#4795dc","#557edb"][i//2]}"/>')
        s.append('<g class="runner" fill="#09243c"><circle cx="3" cy="-3" r="1.6"/><circle cx="3" cy="3" r="1.6"/></g>')
    return "".join(s) + "</svg>\n"


def refresh():
    days = calendar(get(f"https://github.com/users/{OWNER}/contributions"))
    repos = projects()
    names = {"pocket-city-rush":"Pocket City Rush", "AgriFarm-CropDiseas-Detection":"AgriFarm",
             "RAG_Based_DocumentAnalyser":"DocuRAG", "Question-Paper-Generator":"PaperForge Studio",
             "Enterprise-Ai-Assistant":"Enterprise AI Assistant", "newsahayakx":"Sahayak",
             "E-commerce":"Shahid Collection", "Taslimportfolio":"Portfolio", "Sushi-Restaurant":"Sushi Restaurant"}
    recent = []
    for r in repos[:3]:
        name = r["name"]
        recent.append(f'[{names.get(name, name)}](https://github.com/{OWNER}/{name})')
    start, end = "<!-- activity -->", "<!-- /activity -->"
    readme = ROOT / "README.md"
    before, rest = readme.read_text(encoding="utf8").split(start)
    _, after = rest.split(end)
    text = (before + start + "\n\n**Recent pushes** · " + " · ".join(recent)
            + f"\n\nLast 365 days through {days[-1][0]:%d %b %Y} · Brighter squares mark more contributions.\n\n"
            + end + after)
    for name, chase in [("activity", False), ("chase", True)]:
        svg = graphic(days, chase)
        (ASSETS / f"{name}.svg").write_text(svg, encoding="utf8")
        still = re.sub(r'<style>.*?</style>', '<style>.runner{display:none}</style>', svg)
        if chase:
            still = still.replace('</svg>', '<path transform="translate(44 100)" fill="#6af4db" d="M14 0 -9 -10 -4 0 -9 10Z"/></svg>')
        (ASSETS / f"{name}-still.svg").write_text(still, encoding="utf8")
    for svg in ASSETS.glob("*.svg"):
        ElementTree.parse(svg)
    for path in re.findall(r'(?:src|srcset)="\./([^"]+)"', text):
        if not (ROOT / path).is_file():
            raise FileNotFoundError(path)
    readme.write_text(text, encoding="utf8")
    print(len(repos), "projects;", sum(n for _,n in days), "contributions through", days[-1][0])


if __name__ == "__main__":
    refresh()
