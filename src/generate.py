#!/usr/bin/env python3
"""
Issue-to-Blog Generator
Fetches Issues → Renders Jinja2 HTML → Writes to output_dir.
"""
import os
import re
import json
import datetime
from urllib.parse import urlencode

import requests
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

# ── Config ─────────────────────────────────────────────
TOKEN = os.getenv("INPUT_TOKEN", os.getenv("GITHUB_TOKEN", ""))
LABELS = [l.strip() for l in os.getenv("INPUT_LABELS", "").split(",") if l.strip()]
THEME = os.getenv("INPUT_THEME", "default")
OUTPUT_DIR = os.getenv("INPUT_OUTPUT_DIR", "_site")
SITE_TITLE = os.getenv("INPUT_SITE_TITLE", "")
SITE_DESC = os.getenv("INPUT_SITE_DESCRIPTION", "")
REPO = os.getenv("GITHUB_REPOSITORY", "")

OWNER, REPO_NAME = REPO.split("/") if "/" in REPO else ("", "")

API_BASE = "https://api.github.com"

HEADERS = {
    "Accept": "application/vnd.github+json",
    "Authorization": f"Bearer {TOKEN}",
}

# ── Fetch Issues ──────────────────────────────────────
def fetch_issues():
    url = f"{API_BASE}/repos/{REPO}/issues"
    params = {"state": "all", "per_page": 100}
    if LABELS:
        params["labels"] = ",".join(LABELS)

    issues = []
    while url:
        r = requests.get(url, headers=HEADERS, params=params if url.endswith("/issues") else None, timeout=30)
        r.raise_for_status()
        data = r.json()
        if isinstance(data, list):
            issues.extend(data)
        else:
            break
        # Pagination
        if "Link" in r.headers:
            url = None
            for link in r.headers["Link"].split(","):
                if 'rel="next"' in link:
                    url = link[link.index("<")+1:link.index(">")]
                    break
        else:
            url = None
    return issues

# ── Parse front matter from Issue body ──────────────────
def parse_issue(issue):
    body = issue.get("body", "") or ""
    # Extract first H1/H2 as subtitle
    subtitle = ""
    for line in body.split("\n"):
        if line.startswith("# ") or line.startswith("## "):
            subtitle = line.lstrip("# ").strip()
            break
    return {
        "number": issue["number"],
        "title": issue["title"],
        "subtitle": subtitle,
        "body_html": markdown_to_html(body),
        "labels": [l["name"] for l in issue.get("labels", [])],
        "state": issue["state"],
        "created_at": issue["created_at"][:10],
        "updated_at": issue["updated_at"][:10],
        "author": issue["user"]["login"],
        "author_avatar": issue["user"]["avatar_url"],
        "comments": issue["comments"],
        "url": issue["html_url"],
    }

# ── Simple markdown → HTML ─────────────────────────────
def markdown_to_html(md):
    import re
    html = md
    # Escape HTML
    html = html.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    # Headers
    html = re.sub(r'^### (.*?)$', r'<h3>\1</h3>', html, flags=re.M)
    html = re.sub(r'^## (.*?)$', r'<h2>\1</h2>', html, flags=re.M)
    html = re.sub(r'^# (.*?)$', r'<h1>\1</h1>', html, flags=re.M)
    # Bold / italic
    html = re.sub(r'\*\*\*(.*?)\*\*\*', r'<strong><em>\1</em></strong>', html)
    html = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', html)
    html = re.sub(r'\*(.*?)\*', r'<em>\1</em>', html)
    # Code blocks
    html = re.sub(r'```(\w+)?\n(.*?)```', lambda m: f'<pre><code class="language-{m.group(1) or ""}">{m.group(2)}</code></pre>', html, flags=re.S)
    html = re.sub(r'`([^`]+)`', r'<code>\1</code>', html)
    # Links
    html = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', html)
    # Lists
    def replace_list(m):
        lines = m.group(0).split('\n')
        items = [l.lstrip('- ').lstrip('* ').lstrip() for l in lines if l.strip()]
        return '<ul>' + ''.join(f'<li>{it}</li>' for it in items) + '</ul>'
    html = re.sub(r'(^[-*] .+(\n|$))+(\n|$)', replace_list, html, flags=re.M)
    # Paragraphs
    paragraphs = html.split('\n\n')
    html = '\n'.join(f'<p>{p}</p>' if not p.startswith('<') and p.strip() else p for p in paragraphs)
    return html

# ── Render Templates ───────────────────────────────────
def render(issues, tags):
    env = Environment(
        loader=FileSystemLoader(os.path.join(os.path.dirname(__file__), "templates")),
        autoescape=select_autoescape(["html", "xml"])
    )

    ctx = {
        "site_title": SITE_TITLE or f"{REPO_NAME} Blog",
        "site_desc": SITE_DESC,
        "repo": REPO,
        "owner": OWNER,
        "repo_name": REPO_NAME,
        "issues": issues,
        "tags": sorted(set(tags)),
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Index
    tpl = env.get_template("index.html")
    with open(os.path.join(OUTPUT_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(tpl.render(ctx))

    # Individual pages
    tpl_post = env.get_template("post.html")
    for issue in issues:
        slug = re.sub(r'[^\w-]', '-', issue["title"].lower())[:60].strip('-')
        slug = f"{issue['number']}-{slug}"
        os.makedirs(os.path.join(OUTPUT_DIR, slug), exist_ok=True)
        with open(os.path.join(OUTPUT_DIR, slug, "index.html"), "w", encoding="utf-8") as f:
            f.write(tpl_post.render({**ctx, "issue": issue, "slug": slug}))

    # CSS
    css_path = os.path.join(OUTPUT_DIR, "style.css")
    with open(css_path, "w") as f:
        f.write(env.get_template(f"{THEME}.css").render())

# ── Main ────────────────────────────────────────────────
def main():
    print(f"Fetching Issues for {REPO}...")
    raw = fetch_issues()
    print(f"  → {len(raw)} Issues fetched")

    parsed = [parse_issue(i) for i in raw]
    tags = [t for i in parsed for t in i["labels"]]

    print("Rendering HTML...")
    render(parsed, tags)
    print(f"  → Written to {OUTPUT_DIR}/")

    # Write metadata
    meta = {
        "repo": REPO,
        "issue_count": len(parsed),
        "tags": sorted(set(tags)),
        "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    with open(os.path.join(OUTPUT_DIR, "_meta.json"), "w") as f:
        json.dump(meta, f, indent=2)

    print("Done.")

if __name__ == "__main__":
    main()
