from __future__ import annotations

import os
import re
from typing import Any

import requests

from src.models import Repository, WatchEvent


def clean_event_body(body: str | None) -> str:
    if not body:
        return ""
    cleaned_lines: list[str] = []
    for line in body.splitlines():
        lowered = line.lower()
        if "/commit/" in lowered or "commit messages" in lowered:
            continue
        cleaned_lines.append(line)
    cleaned = "\n".join(cleaned_lines)
    return re.sub(r"https://github\.com/[^\s)]+/commit/[a-f0-9]+", "", cleaned)


class GitHubClient:
    """Small wrapper around the GitHub REST API used by this learning project."""

    def __init__(self, token: str | None = None, timeout: int = 20) -> None:
        self.base_url = "https://api.github.com"
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/vnd.github+json",
                "User-Agent": "github-dynamic-agent-learning-project",
                "X-GitHub-Api-Version": "2022-11-28",
            }
        )
        resolved_token = token or os.getenv("GITHUB_TOKEN")
        if resolved_token:
            self.session.headers["Authorization"] = f"Bearer {resolved_token}"

    def fetch_repository_events(self, repo: Repository) -> tuple[list[WatchEvent], dict[str, int]]:
        releases = self.fetch_releases(repo)
        pull_requests = self.fetch_pull_requests(repo)
        issues = self.fetch_issues(repo)
        counts = {
            "releases": len(releases),
            "pull_requests": len(pull_requests),
            "issues": len(issues),
        }
        return [*releases, *pull_requests, *issues], counts

    def fetch_releases(self, repo: Repository, limit: int = 10) -> list[WatchEvent]:
        items = self._get(f"/repos/{repo.full_name}/releases", {"per_page": limit})
        events: list[WatchEvent] = []
        for item in items:
            events.append(
                WatchEvent(
                    source_type="github",
                    source_name=repo.full_name,
                    event_type="release",
                    title=item.get("name") or item.get("tag_name") or "Untitled release",
                    url=item.get("html_url", ""),
                    author=(item.get("author") or {}).get("login", "unknown"),
                    state="published",
                    created_at=item.get("created_at", ""),
                    updated_at=item.get("published_at") or item.get("created_at", ""),
                    body=clean_event_body(item.get("body")),
                    labels=[],
                    comments=0,
                )
            )
        return events

    def fetch_pull_requests(self, repo: Repository, limit: int = 20) -> list[WatchEvent]:
        items = self._get(
            f"/repos/{repo.full_name}/pulls",
            {"state": "closed", "sort": "updated", "direction": "desc", "per_page": limit},
        )
        events: list[WatchEvent] = []
        for item in items:
            state = "merged" if item.get("merged_at") else item.get("state", "closed")
            events.append(
                WatchEvent(
                    source_type="github",
                    source_name=repo.full_name,
                    event_type="pull_request",
                    title=item.get("title", "Untitled pull request"),
                    url=item.get("html_url", ""),
                    author=(item.get("user") or {}).get("login", "unknown"),
                    state=state,
                    created_at=item.get("created_at", ""),
                    updated_at=item.get("updated_at", ""),
                    body=clean_event_body(item.get("body")),
                    labels=[label.get("name", "") for label in item.get("labels", [])],
                    comments=int(item.get("comments", 0) or 0),
                )
            )
        return events

    def fetch_issues(self, repo: Repository, limit: int = 20) -> list[WatchEvent]:
        items = self._get(
            f"/repos/{repo.full_name}/issues",
            {"state": "all", "sort": "updated", "direction": "desc", "per_page": limit},
        )
        events: list[WatchEvent] = []
        for item in items:
            if "pull_request" in item:
                continue
            events.append(
                WatchEvent(
                    source_type="github",
                    source_name=repo.full_name,
                    event_type="issue",
                    title=item.get("title", "Untitled issue"),
                    url=item.get("html_url", ""),
                    author=(item.get("user") or {}).get("login", "unknown"),
                    state=item.get("state", ""),
                    created_at=item.get("created_at", ""),
                    updated_at=item.get("updated_at", ""),
                    body=clean_event_body(item.get("body")),
                    labels=[label.get("name", "") for label in item.get("labels", [])],
                    comments=int(item.get("comments", 0) or 0),
                )
            )
        return events

    def _get(self, path: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        url = f"{self.base_url}{path}"
        response = self.session.get(url, params=params, timeout=self.timeout)
        if response.status_code == 404:
            raise ValueError(f"仓库不存在或不可访问：{path}")
        if response.status_code == 403:
            remaining = response.headers.get("X-RateLimit-Remaining")
            raise RuntimeError(f"GitHub API 访问受限，剩余额度：{remaining}")
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, list):
            return []
        return data
