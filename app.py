from __future__ import annotations

import gradio as gr

from src.config import (
    add_repository,
    ensure_project_files,
    load_environment,
    load_repositories,
    remove_repository,
)
from src.report_writer import list_reports, read_report
from src.simple_agent import SimpleGitHubAgent


load_environment()
ensure_project_files()


def render_repositories() -> str:
    repos = load_repositories()
    if not repos:
        return "当前没有订阅仓库。请添加一个公开仓库，例如 `openai/openai-python`。"
    lines = ["### 当前订阅仓库", ""]
    for index, repo in enumerate(repos, start=1):
        lines.append(f"{index}. `{repo.full_name}`")
    return "\n".join(lines)


def add_repo_ui(full_name: str) -> tuple[str, str]:
    try:
        _, message = add_repository(full_name)
    except Exception as exc:
        message = f"添加失败：{exc}"
    return message, render_repositories()


def remove_repo_ui(full_name: str) -> tuple[str, str]:
    try:
        _, message = remove_repository(full_name)
    except Exception as exc:
        message = f"删除失败：{exc}"
    return message, render_repositories()


def sync_updates_ui() -> tuple[str, str]:
    agent = SimpleGitHubAgent()
    results, logs = agent.sync_updates()
    if not results:
        summary = "暂无同步结果。"
    else:
        lines = ["### 同步结果", ""]
        for result in results:
            if result.error:
                lines.append(f"- `{result.repo}` 同步失败：{result.error}")
            else:
                lines.append(
                    f"- `{result.repo}`: releases={result.releases}, "
                    f"PR={result.pull_requests}, issues={result.issues}, total={result.total}"
                )
        summary = "\n".join(lines)
    return summary, "\n".join(logs)


def generate_report_ui() -> tuple[str, str]:
    agent = SimpleGitHubAgent()
    content, status = agent.generate_daily_report()
    return status, content


def refresh_reports_ui() -> gr.Dropdown:
    return gr.Dropdown(choices=list_reports())


def read_report_ui(filename: str) -> str:
    return read_report(filename)


with gr.Blocks(title="GitHub Watch Agent") as demo:
    gr.Markdown(
        """
        # GitHub Watch Agent

        一个用 **Python + Gradio + 手写 Agent** 实现的学习项目。
        当前版本只检索 releases、Pull Requests、Issues，不拉取 commits。
        """
    )

    with gr.Tab("订阅管理"):
        repo_input = gr.Textbox(label="GitHub 仓库", placeholder="owner/repo，例如 openai/openai-python")
        with gr.Row():
            add_button = gr.Button("添加订阅", variant="primary")
            remove_button = gr.Button("删除订阅")
        repo_message = gr.Textbox(label="操作结果", interactive=False)
        repo_list = gr.Markdown(render_repositories())
        add_button.click(add_repo_ui, inputs=repo_input, outputs=[repo_message, repo_list])
        remove_button.click(remove_repo_ui, inputs=repo_input, outputs=[repo_message, repo_list])

    with gr.Tab("更新检索"):
        sync_button = gr.Button("拉取 GitHub 更新", variant="primary")
        sync_summary = gr.Markdown("点击按钮后会检索所有订阅仓库。")
        sync_logs = gr.Textbox(label="运行日志", lines=12, interactive=False)
        sync_button.click(sync_updates_ui, outputs=[sync_summary, sync_logs])

    with gr.Tab("报告生成"):
        report_button = gr.Button("生成日报", variant="primary")
        report_status = gr.Textbox(label="生成状态", interactive=False)
        report_preview = gr.Markdown("生成后会在这里展示最新报告。")
        report_button.click(generate_report_ui, outputs=[report_status, report_preview])

    with gr.Tab("历史报告"):
        with gr.Row():
            report_dropdown = gr.Dropdown(label="选择报告", choices=list_reports())
            refresh_button = gr.Button("刷新列表")
        historical_report = gr.Markdown("请选择一份报告。")
        refresh_button.click(refresh_reports_ui, outputs=report_dropdown)
        report_dropdown.change(read_report_ui, inputs=report_dropdown, outputs=historical_report)


if __name__ == "__main__":
    demo.launch()
