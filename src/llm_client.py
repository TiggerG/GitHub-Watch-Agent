from __future__ import annotations

import os

from openai import OpenAI


class LLMClient:
    """OpenAI-compatible client with a safe fallback when no API key is set."""

    def __init__(self) -> None:
        self.api_key = os.getenv("LLM_API_KEY")
        self.base_url = os.getenv("LLM_BASE_URL") or "https://api.openai.com/v1"
        self.model = os.getenv("LLM_MODEL") or "gpt-4o-mini"

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        if not self.enabled:
            raise RuntimeError("LLM_API_KEY 未配置，跳过 AI 生成。")
        client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        return response.choices[0].message.content or ""
