# Watch Agent

Watch Agent 是一个用 Python 和 Gradio 构建的关注源动态分析 Agent。当前 v0.x 版本以 GitHub 为唯一实际数据源，通过 GitHub API 检索公开仓库的 releases、Pull Requests、Issues，然后用手写 Agent 生成 Markdown 分析报告。

长期方向是扩展为多来源 Watch Agent：GitHub、RSS/网站热点、X 热点等都可以作为关注源。v0.2.0 只做轻量多来源架构预留，暂不接入 RSS、X 或网页抓取。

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
  prompts/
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

1. 在“订阅管理”添加公开 GitHub 仓库，例如 `openai/openai-python`
2. 在“更新检索”拉取 releases、PR、issues
3. 在“报告生成”生成关注源动态分析报告
4. 在“历史报告”查看本地报告

## 多来源预留

当前配置文件仍是 `config/repos.yaml`，订阅输入仍使用 GitHub 仓库格式 `owner/repo`。后续接入 RSS、网站热点、X 等来源时，会迁移到更通用的 `config/sources.yaml`。

内部事件模型已经使用通用字段：

- `source_type`
- `source_name`
- `event_type`
- `title`
- `url`
- `author`
- `body`
- `labels`
- `score`

## Prompt 管理

AI 报告生成相关提示词统一放在 `prompts/` 目录：

- `report_system.md`
- `report_user_intro.md`
- `report_event_template.md`
- `report_user_instructions.md`

调整报告风格、结构或约束时，优先修改这些 prompt 文件。

## 可选配置

`.env` 里可以配置：

```env
GITHUB_TOKEN=
LLM_API_KEY=
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

如果没有配置 `LLM_API_KEY`，项目会自动生成规则版报告，仍然可以完整跑通流程。
