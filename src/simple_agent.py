from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from src.config import load_events, load_repositories, save_events
from src.github_client import GitHubClient
from src.llm_client import LLMClient
from src.models import SyncResult, WatchEvent
from src.prompt_loader import load_prompt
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


class WatchAgent:
    """A small hand-written Agent: observe sources, filter events, summarize, act."""

    def __init__(self) -> None:
        self.github = GitHubClient()
        self.llm = LLMClient()

    def sync_updates(self) -> tuple[list[SyncResult], list[str]]:
        repos = load_repositories()
        logs: list[str] = []
        results: list[SyncResult] = []
        all_events: list[WatchEvent] = []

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
            content = "# 关注源动态分析报告\n\n还没有事件数据。请先在“更新检索”中拉取关注源动态。"
            path = save_daily_report(content)
            return content, f"没有事件数据，已生成空报告：{path.name}"

        selected_events = self.filter_events(events)
        if not selected_events:
            selected_events = sorted(events, key=lambda item: item.updated_at, reverse=True)[:10]
        selected_events = self.prepare_llm_events(selected_events)

        try:
            content = self.generate_ai_report(selected_events)
            status = "已使用 LLM 生成日报。"
        except Exception as exc:
            content = self.generate_rule_based_report(selected_events, note=f"AI 生成失败，使用规则报告。原因：{exc}")
            status = "LLM 不可用，已生成规则版日报。"

        path = save_daily_report(content)
        return content, f"{status} 文件：{path.name}"

    def score_event(self, event: WatchEvent) -> int:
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

    def filter_events(self, events: list[WatchEvent]) -> list[WatchEvent]:
        scored = [event for event in events if event.score >= 4 or event.event_type == "release"]
        return sorted(scored, key=lambda item: (item.score, item.updated_at), reverse=True)[:30]

    def prepare_llm_events(self, events: list[WatchEvent]) -> list[WatchEvent]:
        return sorted(events, key=lambda item: (item.score, item.updated_at), reverse=True)[:20]

    def generate_ai_report(self, events: list[WatchEvent]) -> str:
        system_prompt = (
            "你是 Watch Agent 的报告生成器。"
            "请严格遵循用户提供的 Markdown 提示词生成报告。"
        )
        event_lines: list[str] = []
        for event in events:
            labels = ", ".join(event.labels or [])
            event_lines.append(
                "\n".join(
                    [
                        f"- source_type: {event.source_type}",
                        f"  source_name: {event.source_name}",
                        f"  type: {event.event_type}",
                        f"  title: {event.title}",
                        f"  state: {event.state}",
                        f"  labels: {labels}",
                        f"  comments: {event.comments}",
                        f"  score: {event.score}",
                        f"  url: {event.url}",
                        f"  summary: {self.compact_body(event.body)}",
                    ]
                )
            )
        user_prompt = load_prompt("report_generation.md").format(events="\n\n".join(event_lines))
        return self.llm.complete(system_prompt=system_prompt, user_prompt=user_prompt)

    def compact_body(self, body: str, limit: int = 300) -> str:
        text = " ".join(body.split())
        if len(text) <= limit:
            return text
        return f"{text[:limit]}..."

    def generate_rule_based_report(self, events: list[WatchEvent], note: str | None = None) -> str:
        grouped: dict[str, list[WatchEvent]] = defaultdict(list)
        by_source: dict[str, list[WatchEvent]] = defaultdict(list)
        for event in events:
            grouped[event.event_type].append(event)
            by_source[event.source_name].append(event)

        lines = [
            "# 关注源动态分析报告",
            "",
            f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
        ]
        if note:
            lines.extend([f"> {note}", ""])

        top_events = sorted(events, key=lambda item: item.score, reverse=True)[:5]
        lines.extend(["## 今日重点", ""])
        for event in top_events:
            lines.append(
                f"- [{event.source_name}] [{event.title}]({event.url})，"
                f"类型：{event.event_type}，重要性：{event.score}"
            )
        if not top_events:
            lines.append("- 暂无重点事件。")

        lines.extend(["", "## 重要更新", ""])
        important_events = sorted(events, key=lambda item: item.score, reverse=True)[:12]
        if important_events:
            for event in important_events:
                labels = f" 标签：{', '.join(event.labels or [])}。" if event.labels else ""
                lines.append(
                    f"- [{event.source_name}] [{event.title}]({event.url})，"
                    f"类型：{event.event_type}，状态：{event.state}。{labels}"
                )
        else:
            lines.append("- 暂无重要更新。")

        risky_events = [event for event in events if event.score >= 7]
        lines.extend(["", "## 风险提醒", ""])
        if risky_events:
            for event in risky_events[:8]:
                lines.append(f"- [{event.source_name}] [{event.title}]({event.url}) 可能值得重点关注。")
        else:
            lines.append("- 暂未发现明显高风险事件。")

        lines.extend(["", "## 建议关注", ""])
        lines.append("- 优先查看高分 release、merged PR 和带有 bug/security/breaking/regression 标签的 issue。")
        lines.append("- 如果某个关注源的 issue 讨论量明显升高，建议进入原链接阅读上下文。")

        lines.extend(["", "## 来源明细", ""])
        for source_name, source_events in sorted(by_source.items()):
            counts = defaultdict(int)
            for event in source_events:
                counts[event.event_type] += 1
            summary = "，".join(f"{event_type}: {count}" for event_type, count in sorted(counts.items()))
            lines.append(f"- {source_name}: {summary}")
        return "\n".join(lines)

    def dedupe_events(self, events: list[WatchEvent]) -> list[WatchEvent]:
        deduped: dict[str, WatchEvent] = {}
        for event in events:
            key = f"{event.source_type}|{event.source_name}|{event.event_type}|{event.url}"
            deduped[key] = event
        return sorted(deduped.values(), key=lambda item: item.updated_at, reverse=True)


SimpleGitHubAgent = WatchAgent
