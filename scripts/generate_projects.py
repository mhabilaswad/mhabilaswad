#!/usr/bin/env python3
"""Update the profile README with recently pushed public repositories."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

USERNAME = os.getenv("GITHUB_USERNAME", "mhabilaswad")
TOKEN = os.getenv("GITHUB_TOKEN")
README = Path("README.md")
START = "<!-- PROJECTS:START -->"
END = "<!-- PROJECTS:END -->"
MAX_PROJECTS = 6
EXCLUDED = {USERNAME.lower()}  # Exclude the special profile repository.


def api_get(url: str):
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "profile-project-refresh",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    request = Request(url, headers=headers)
    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(f"GitHub API request failed for {url}: {exc}") from exc


def short_date(value: str) -> str:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt.astimezone(timezone.utc).strftime("%d %b %Y")


def project_card(repo: dict) -> str:
    name = escape(repo["name"])
    description = escape(repo.get("description") or "No repository description yet.")
    language = escape(repo.get("language") or "Code")
    url = escape(repo["html_url"], quote=True)
    pushed = short_date(repo["pushed_at"])
    stars = repo.get("stargazers_count", 0)
    forks = repo.get("forks_count", 0)
    return f"""
<td width="50%" valign="top">
  <h3><a href="{url}">{name}</a></h3>
  <p>{description}</p>
  <p>
    <sub><code>{language}</code> &nbsp; ★ {stars} &nbsp; Forks {forks}</sub><br/>
    <sub>Updated {pushed}</sub>
  </p>
</td>"""


def build_cards(repositories: list[dict]) -> str:
    if not repositories:
        return '<p align="center"><i>No eligible public project repositories were found.</i></p>'

    cells = [project_card(repo) for repo in repositories]
    rows = []
    for index in range(0, len(cells), 2):
        left = cells[index]
        right = cells[index + 1] if index + 1 < len(cells) else '<td width="50%"></td>'
        rows.append(f"<tr>{left}{right}</tr>")
    return '<table>\n' + "\n".join(rows) + "\n</table>"


def main() -> int:
    if not README.exists():
        raise RuntimeError("README.md was not found in the repository root.")

    url = f"https://api.github.com/users/{USERNAME}/repos?type=owner&sort=pushed&direction=desc&per_page=100"
    repositories = api_get(url)

    if not isinstance(repositories, list):
        raise RuntimeError("Unexpected GitHub API response; README was not modified.")

    eligible = [
        repo for repo in repositories
        if not repo.get("fork")
        and not repo.get("archived")
        and not repo.get("disabled")
        and repo.get("size", 0) > 0
        and repo.get("name", "").lower() not in EXCLUDED
        and repo.get("visibility", "public") == "public"
        and repo.get("pushed_at")
    ]
    eligible.sort(key=lambda repo: repo["pushed_at"], reverse=True)
    selected = eligible[:MAX_PROJECTS]

    original = README.read_text(encoding="utf-8")
    if START not in original or END not in original:
        raise RuntimeError("Project markers are missing from README.md; no changes made.")

    start_index = original.index(START) + len(START)
    end_index = original.index(END)
    if end_index < start_index:
        raise RuntimeError("Project markers are in the wrong order; no changes made.")

    generated = "\n" + build_cards(selected) + "\n"
    updated = original[:start_index] + generated + original[end_index:]

    if updated != original:
        README.write_text(updated, encoding="utf-8")
        print(f"Updated README with {len(selected)} recently pushed public repositories.")
    else:
        print("No README changes required.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
