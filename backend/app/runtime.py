"""Runtime boundary for Personal Butler.

The DSH adapter remains deliberately explicit: integrate only after the installed
DeepSeek Harness version's public invocation/session API has been verified.
"""
import asyncio
import os
from typing import Protocol


class AgentRuntime(Protocol):
    async def run(self, *, agent: dict, prompt: str, memory: list[dict] | None = None) -> str: ...


class MockRuntime:
    async def run(self, *, agent: dict, prompt: str, memory: list[dict] | None = None) -> str:
        await asyncio.sleep(0.15)
        memory_note = ""
        if memory:
            memory_note = "\n已加载相关个人记忆：" + "；".join(
                item["title"] for item in memory[:5]
            )
        return (
            f"【{agent['name']} · 演示模式】\n"
            f"我已收到你的个人事务请求：{prompt}"
            f"{memory_note}\n\n"
            "当前使用 Mock Runtime，尚未连接真实模型。配置模型 Runtime 后即可进行真实推理。"
        )


class OpenAICompatibleRuntime:
    """Minimal OpenAI-compatible chat adapter (DeepSeek API compatible)."""

    def __init__(self):
        self.api_key = os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY")
        self.base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
        self.model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

    async def run(self, *, agent: dict, prompt: str, memory: list[dict] | None = None) -> str:
        if not self.api_key:
            raise RuntimeError("Missing DEEPSEEK_API_KEY (or OPENAI_API_KEY)")
        try:
            import httpx
        except ImportError as exc:
            raise RuntimeError("Install httpx to use the DeepSeek-compatible runtime") from exc

        memory_text = "\n".join(
            f"- {item['title']}: {item['content']}" for item in (memory or [])[:8]
        )
        system = (
            f"你是个人助手中的数字人「{agent['name']}」。\n"
            f"角色：{agent.get('role', 'general')}\n"
            f"行为规范：{agent.get('instructions', '')}\n"
            "请使用中文，优先帮助处理真实个人事务，不要默认把任务理解为编程。"
        )
        if memory_text:
            system += "\n以下是相关个人记忆，仅在与当前请求相关时使用：\n" + memory_text
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                f"{self.base_url}/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": agent.get("model") if agent.get("model") not in ("", "default") else self.model,
                    "messages": [{"role": "system", "content": system},
                                 {"role": "user", "content": prompt}],
                    "temperature": 0.6,
                },
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]


class DshRuntime:
    """Placeholder for native DSH integration; do not pretend this is wired."""

    async def run(self, *, agent: dict, prompt: str, memory: list[dict] | None = None) -> str:
        raise NotImplementedError(
            "Native DSH adapter pending verification of installed DSH invocation, "
            "session, streaming, cancellation and tool-permission APIs."
        )


def build_runtime() -> AgentRuntime:
    mode = os.getenv("BUTLER_RUNTIME", "mock").lower()
    if mode in ("deepseek", "openai-compatible"):
        return OpenAICompatibleRuntime()
    if mode == "dsh":
        return DshRuntime()
    return MockRuntime()
