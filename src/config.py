from __future__ import annotations

import json
from pathlib import Path

import yaml
from dotenv import load_dotenv

from src.models import GitHubEvent, Repository


ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT_DIR / "config"
DATA_DIR = ROOT_DIR / "data"
REPORTS_DIR = ROOT_DIR / "reports"
REPOS_FILE = CONFIG_DIR / "repos.yaml"
EVENTS_FILE = DATA_DIR / "events.json"


def ensure_project_files() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if not REPOS_FILE.exists():
        REPOS_FILE.write_text("repos: []\n", encoding="utf-8")
    if not EVENTS_FILE.exists():
        EVENTS_FILE.write_text("[]\n", encoding="utf-8")


def load_environment() -> None:
    load_dotenv(ROOT_DIR / ".env")


def parse_repo_full_name(full_name: str) -> Repository:
    cleaned = full_name.strip().removeprefix("https://github.com/").strip("/")
    parts = cleaned.split("/")
    if len(parts) != 2 or not all(parts):
        raise ValueError("仓库格式应为 owner/repo，例如 openai/openai-python")
    return Repository(owner=parts[0], name=parts[1])


def load_repositories() -> list[Repository]:
    ensure_project_files()
    data = yaml.safe_load(REPOS_FILE.read_text(encoding="utf-8")) or {}
    repos: list[Repository] = []
    for item in data.get("repos", []):
        if isinstance(item, str):
            repos.append(parse_repo_full_name(item))
        elif isinstance(item, dict):
            repos.append(Repository(owner=item["owner"], name=item["name"]))
    return repos


def save_repositories(repos: list[Repository]) -> None:
    ensure_project_files()
    data = {"repos": [{"owner": repo.owner, "name": repo.name} for repo in repos]}
    REPOS_FILE.write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )


def add_repository(full_name: str) -> tuple[bool, str]:
    repo = parse_repo_full_name(full_name)
    repos = load_repositories()
    if any(existing.full_name.lower() == repo.full_name.lower() for existing in repos):
        return False, f"{repo.full_name} 已经在订阅列表中。"
    repos.append(repo)
    save_repositories(repos)
    return True, f"已添加订阅：{repo.full_name}"


def remove_repository(full_name: str) -> tuple[bool, str]:
    repo = parse_repo_full_name(full_name)
    repos = load_repositories()
    kept = [item for item in repos if item.full_name.lower() != repo.full_name.lower()]
    if len(kept) == len(repos):
        return False, f"未找到订阅：{repo.full_name}"
    save_repositories(kept)
    return True, f"已删除订阅：{repo.full_name}"


def load_events() -> list[GitHubEvent]:
    ensure_project_files()
    try:
        raw_events = json.loads(EVENTS_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        raw_events = []
    return [GitHubEvent.from_dict(item) for item in raw_events]


def save_events(events: list[GitHubEvent]) -> None:
    ensure_project_files()
    payload = [event.to_dict() for event in events]
    EVENTS_FILE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
