"""Runtime boundary. Mock runtime is executable; DSH adapter is intentionally pending."""
import asyncio
from typing import Protocol

class AgentRuntime(Protocol):
    async def run(self, *, agent: dict, prompt: str) -> str: ...

class MockRuntime:
    async def run(self, *, agent: dict, prompt: str) -> str:
        await asyncio.sleep(0.15)
        return f"[{agent['name']}] 已收到任务：{prompt}\n\n这是 Mock Runtime 的演示结果。"

class DshRuntime:
    async def run(self, *, agent: dict, prompt: str) -> str:
        raise NotImplementedError(
            "DSH adapter pending: verify the installed DSH invocation, session, "
            "streaming, cancellation and tool-permission APIs before integration."
        )
