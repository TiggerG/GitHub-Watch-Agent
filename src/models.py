from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class Repository:
    owner: str
    name: str

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"


@dataclass
class WatchSource:
    source_type: str
    name: str
    url: str = ""


@dataclass
class WatchEvent:
    source_type: str
    source_name: str
    event_type: str
    title: str
    url: str
    author: str
    state: str
    created_at: str
    updated_at: str
    body: str = ""
    labels: list[str] | None = None
    comments: int = 0
    score: int = 0

    @property
    def repo(self) -> str:
        """Backward-compatible alias while GitHub remains the only source."""
        return self.source_name

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["labels"] = self.labels or []
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WatchEvent":
        return cls(
            source_type=data.get("source_type", "github"),
            source_name=data.get("source_name") or data.get("repo", ""),
            event_type=data.get("event_type", ""),
            title=data.get("title", ""),
            url=data.get("url", ""),
            author=data.get("author", ""),
            state=data.get("state", ""),
            created_at=data.get("created_at", ""),
            updated_at=data.get("updated_at", ""),
            body=data.get("body", ""),
            labels=data.get("labels", []),
            comments=int(data.get("comments", 0) or 0),
            score=int(data.get("score", 0) or 0),
        )


GitHubEvent = WatchEvent


@dataclass
class SyncResult:
    repo: str
    releases: int
    pull_requests: int
    issues: int
    error: str | None = None

    @property
    def total(self) -> int:
        return self.releases + self.pull_requests + self.issues


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()
