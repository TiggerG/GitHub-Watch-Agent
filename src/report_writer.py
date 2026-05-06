from __future__ import annotations

from datetime import datetime
from pathlib import Path

from src.config import REPORTS_DIR, ensure_project_files


def save_daily_report(content: str) -> Path:
    ensure_project_files()
    filename = f"{datetime.now().strftime('%Y-%m-%d-%H%M%S')}-daily.md"
    path = REPORTS_DIR / filename
    path.write_text(content, encoding="utf-8")
    return path


def list_reports() -> list[str]:
    ensure_project_files()
    return sorted([path.name for path in REPORTS_DIR.glob("*.md")], reverse=True)


def read_report(filename: str) -> str:
    ensure_project_files()
    if not filename:
        return "请选择一份报告。"
    path = (REPORTS_DIR / filename).resolve()
    reports_dir = REPORTS_DIR.resolve()
    if reports_dir not in path.parents:
        return "报告路径无效。"
    if not path.exists():
        return "报告不存在。"
    return path.read_text(encoding="utf-8")
