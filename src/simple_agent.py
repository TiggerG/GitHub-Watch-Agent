from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from src.config import load_events, load_repositories, save_events
from src.github_client import GitHubClient
from src.llm_client import LLMClient
from src.models import GitHubEvent, SyncResult
from src.report_writer import save_daily_report


IMPORTANT_LABEL_KEYWORDS = (
    "security",
    "bug",
    "breaking",
    "regression",
    "critical",
    "release",
    "high priority",
)


class SimpleGitHubAgent:
    """A small hand-written Agent: observe, filter, think, summarize, act."""

    def __init__(self) -> None:
        self.github = GitHubClient()
        self.llm = LLMClient()

    def sync_updates(self) -> tuple[list[SyncResult], list[str]]:
        repos = load_repositories()
        logs: list[str] = []
        results: list[SyncResult] = []
        all_events: list[GitHubEvent] = []

        if not repos:
            return [], ["还没有订阅仓库，请先添加 owner/repo。"]

        for repo in repos:
            try:
                logs.append(f"开始检索 {repo.full_name} ...")
                events, counts = self.github.fetch_repository_events(repo)
                for event in events:
                    event.score = self.score_event(event)
                all_events.extend(events)
                results.append(
                    SyncResult(
                        repo=repo.full_name,
                        releases=counts["releases"],
                        pull_requests=counts["pull_requests"],
                        issues=counts["issues"],
                    )
                )
                logs.append(
                    f"完成 {repo.full_name}: releases={counts['releases']}, "
                    f"PR={counts['pull_requests']}, issues={counts['issues']}"
                )
            except Exception as exc:
                results.append(SyncResult(repo=repo.full_name, releases=0, pull_requests=0, issues=0, error=str(exc)))
                logs.append(f"检索失败 {repo.full_name}: {exc}")

        save_events(self.dedupe_events(all_events))
        logs.append(f"已保存 {len(all_events)} 条事件到 data/events.json。")
        return results, logs

    def generate_daily_report(self) -> tuple[str, str]:
        events = load_events()
        if not events:
            content = "# GitHub 动态日报\n\n还没有事件数据。请先在“更新检索”中拉取仓库动态。"
            path = save_daily_report(content)
            return content, f"没有事件数据，已生成空报告：{path.name}"

        selected_events = self.filter_events(events)
        if not selected_events:
            selected_events = sorted(events, key=lambda item: item.updated_at, reverse=True)[:10]

        try:
            content = self.generate_ai_report(selected_events)
            status = "已使用 LLM 生成日报。"
        except Exception as exc:
            content = self.generate_rule_based_report(selected_events, note=f"AI 生成失败，使用规则报告。原因：{exc}")
            status = "LLM 不可用，已生成规则版日报。"

        path = save_daily_report(content)
        return content, f"{status} 文件：{path.name}"

    def score_event(self, event: GitHubEvent) -> int:
        score = 1
        labels = " ".join(event.labels or []).lower()
        title = event.title.lower()
        body = event.body.lower()

        if event.event_type == "release":
            score += 5
        if event.event_type == "pull_request" and event.state == "merged":
            score += 3
        if event.event_type == "issue" and event.comments >= 5:
            score += 2
        if any(keyword in labels or keyword in title or keyword in body for keyword in IMPORTANT_LABEL_KEYWORDS):
            score += 4
        if event.comments >= 10:
            score += 2
        return score

    def filter_events(self, events: list[GitHubEvent]) -> list[GitHubEvent]:
        scored = [event for event in events if event.score >= 4 or event.event_type == "release"]
        return sorted(scored, key=lambda item: (item.score, item.updated_at), reverse=True)[:30]

    def generate_ai_report(self, events: list[GitHubEvent]) -> str:
        system_prompt = (
            "你是一个面向开发者和项目负责人的 GitHub 动态分析 Agent。"
            "请用中文生成简洁、可行动的 Markdown 日报。不要提及 commits。"
        )
        user_prompt = "请根据这些 GitHub 事件生成日报：\n\n"
        for event in events:
            labels = ", ".join(event.labels or [])
            user_prompt += (
                f"- repo: {event.repo}\n"
                f"  type: {event.event_type}\n"
                f"  title: {event.title}\n"
                f"  state: {event.state}\n"
                f"  labels: {labels}\n"
                f"  comments: {event.comments}\n"
                f"  score: {event.score}\n"
                f"  url: {event.url}\n"
                f"  body: {event.body[:500]}\n"
            )
        user_prompt += (
            "\n报告结构必须包含：今日重点、Releases、Pull Requests、Issues、风险提醒、建议关注。"
            "每个要点尽量附上原链接。"
        )
        return self.llm.complete(system_prompt=system_prompt, user_prompt=user_prompt)

    def generate_rule_based_report(self, events: list[GitHubEvent], note: str | None = None) -> str:
        grouped: dict[str, list[GitHubEvent]] = defaultdict(list)
        for event in events:
            grouped[event.event_type].append(event)

        lines = [
            "# GitHub 动态日报",
            "",
            f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
        ]
        if note:
            lines.extend([f"> {note}", ""])

        top_events = sorted(events, key=lambda item: item.score, reverse=True)[:5]
        lines.extend(["## 今日重点", ""])
        for event in top_events:
            lines.append(f"- [{event.repo}] [{event.title}]({event.url})，类型：{event.event_type}，重要性：{event.score}")
        if not top_events:
            lines.append("- 暂无重点事件。")

        sections = [
            ("release", "## Releases"),
            ("pull_request", "## Pull Requests"),
            ("issue", "## Issues"),
        ]
        for event_type, heading in sections:
            lines.extend(["", heading, ""])
            items = grouped.get(event_type, [])
            if not items:
                lines.append("- 暂无。")
                continue
            for event in items[:10]:
                labels = f" 标签：{', '.join(event.labels or [])}。" if event.labels else ""
                lines.append(f"- [{event.repo}] [{event.title}]({event.url})，状态：{event.state}。{labels}")

        risky_events = [event for event in events if event.score >= 7]
        lines.extend(["", "## 风险提醒", ""])
        if risky_events:
            for event in risky_events[:8]:
                lines.append(f"- [{event.repo}] [{event.title}]({event.url}) 可能值得重点关注。")
        else:
            lines.append("- 暂未发现明显高风险事件。")

        lines.extend(["", "## 建议关注", ""])
        lines.append("- 优先查看高分 release、merged PR 和带有 bug/security/breaking/regression 标签的 issue。")
        lines.append("- 如果某个仓库 issue 讨论量明显升高，建议进入 GitHub 原链接阅读上下文。")
        return "\n".join(lines)

    def dedupe_events(self, events: list[GitHubEvent]) -> list[GitHubEvent]:
        deduped: dict[str, GitHubEvent] = {}
        for event in events:
            key = f"{event.repo}|{event.event_type}|{event.url}"
            deduped[key] = event
        return sorted(deduped.values(), key=lambda item: item.updated_at, reverse=True)
