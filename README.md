# GitHub Watch Agent

这是一个用于学习 Python 和 AI Agent 入门的小项目。它使用 Gradio 提供界面，通过 GitHub API 检索公开仓库的 releases、Pull Requests、Issues，然后用一个手写 Simple Agent 生成 Markdown 日报。

当前版本刻意保持简单：

- 不使用 LangChain
- 不做 GitHub OAuth
- 不做数据库
- 不做通知系统
- 不拉取 commits

## 目录结构

```text
github-agent/
  app.py
  requirements.txt
  .env.example
  config/
    repos.yaml
  data/
    events.json
  reports/
  src/
    config.py
    github_client.py
    models.py
    simple_agent.py
    llm_client.py
    report_writer.py
```

## 快速开始

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```

打开 Gradio 给出的本地地址后，可以：

1. 在“订阅管理”添加公开仓库，例如 `openai/openai-python`
2. 在“更新检索”拉取 releases、PR、issues
3. 在“报告生成”生成日报
4. 在“历史报告”查看本地报告

## 可选配置

`.env` 里可以配置：

```env
GITHUB_TOKEN=
LLM_API_KEY=
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

如果没有配置 `LLM_API_KEY`，项目会自动生成规则版报告，仍然可以完整跑通流程。
