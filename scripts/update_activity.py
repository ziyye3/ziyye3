#!/usr/bin/env python3
"""Update the marked section of the profile README with public GitHub events."""
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
import json
import re
import urllib.error
import urllib.request

USER = "ziyye3"
PROFILE_REPO = f"{USER}/{USER}".lower()
START = "<!-- ACTIVITY:START -->"
END = "<!-- ACTIVITY:END -->"
MAX_ITEMS = 2
KOREA = timezone(timedelta(hours=9))
REPO_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
SHA_PATTERN = re.compile(r"^[0-9a-fA-F]{40}$")


def activity_for(event):
    """Return safe display text and a GitHub URL, or None for excluded events."""
    if event.get("public") is not True:
        return None
    repo = event.get("repo", {}).get("name", "")
    if not REPO_PATTERN.fullmatch(repo) or repo.lower() == PROFILE_REPO:
        return None
    payload = event.get("payload") or {}
    kind = event.get("type")
    repo_url = f"https://github.com/{repo}"
    if kind == "PushEvent":
        head = payload.get("head", "")
        if not SHA_PATTERN.fullmatch(head):
            return None
        label = f"Pushed to {repo}"
        url = f"{repo_url}/commit/{head}"
    elif kind == "PullRequestEvent":
        number = payload.get("number")
        action = payload.get("action")
        if type(number) is not int or number < 1 or action not in ("opened", "closed", "reopened"):
            return None
        merged = (payload.get("pull_request") or {}).get("merged") is True
        verb = "Merged" if action == "closed" and merged else action.capitalize()
        label = f"{verb} PR #{number} in {repo}"
        url = f"{repo_url}/pull/{number}"
    elif kind == "IssuesEvent":
        issue = payload.get("issue") or {}
        number = issue.get("number")
        action = payload.get("action")
        if type(number) is not int or number < 1 or action not in ("opened", "closed", "reopened"):
            return None
        label = f"{action.capitalize()} issue #{number} in {repo}"
        url = f"{repo_url}/issues/{number}"
    else:
        return None
    try:
        date = datetime.fromisoformat(event["created_at"].replace("Z", "+00:00")).astimezone(KOREA).strftime("%Y.%m.%d")
    except (KeyError, TypeError, ValueError):
        return None
    return label, url, date


def make_items(events):
    items = []
    seen = set()
    for event in events:
        activity = activity_for(event)
        if activity is None or activity[1] in seen:
            continue
        seen.add(activity[1])
        items.append(activity)
        if len(items) >= MAX_ITEMS:
            break
    return items


def render(items):
    if not items:
        return '      <p align="center">...</p>'
    rows = []
    for index, (label, url, date) in enumerate(items[:MAX_ITEMS]):
        if index:
            rows.append('      <p align="center">· ⋆ · ⋆ ·</p>')
        rows.append(f'      <p align="center">✧ <a href="{escape(url, quote=True)}">{escape(label)}</a><br>{escape(date)}</p>')
    return "\n".join(rows)


def update_readme(path, items):
    source = path.read_text(encoding="utf-8")
    if source.count(START) != 1 or source.count(END) != 1 or source.index(START) >= source.index(END):
        raise ValueError("README must contain exactly one ordered pair of activity markers")
    before, rest = source.split(START, 1)
    _, after = rest.split(END, 1)
    updated = before + START + "\n" + render(items) + "\n      " + END + after
    if updated != source:
        path.write_text(updated, encoding="utf-8")


def fetch_events():
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "ziyye3-profile-activity"}
    events = []
    for page in (1, 2, 3):
        request = urllib.request.Request(
            f"https://api.github.com/users/{USER}/events/public?per_page=100&page={page}", headers=headers
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
        if not isinstance(data, list):
            raise ValueError("GitHub API response was not a list")
        events.extend(data)
        if len(data) < 100:
            break
    return events


def main():
    try:
        events = fetch_events()
        items = make_items(events)
        update_readme(Path("README.md"), items)
        print(f"Updated README with {len(items)} public activities.")
    except (OSError, ValueError, urllib.error.URLError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Activity update failed; README was not changed: {exc}")


if __name__ == "__main__":
    main()
