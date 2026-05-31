"""
DeepSeek 大模型服务 - 统一调用入口
"""
import json
import httpx
from config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL


class DeepSeekService:
    def __init__(self):
        self.api_key = DEEPSEEK_API_KEY
        self.base_url = DEEPSEEK_BASE_URL
        self.model = DEEPSEEK_MODEL

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def chat(
        self,
        messages: list,
        system_prompt: str = "",
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str:
        """通用对话接口"""
        full_messages = []
        if system_prompt:
            full_messages.append({"role": "system", "content": system_prompt})
        full_messages.extend(messages)

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{self.base_url}/v1/chat/completions",
                headers=self._headers(),
                json={
                    "model": self.model,
                    "messages": full_messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

    async def chat_with_json_output(
        self,
        messages: list,
        system_prompt: str = "",
        temperature: float = 0.3,
    ) -> dict:
        """对话并返回 JSON 结构化输出"""
        full_messages = []
        if system_prompt:
            full_messages.append({"role": "system", "content": system_prompt})
        full_messages.extend(messages)

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{self.base_url}/v1/chat/completions",
                headers=self._headers(),
                json={
                    "model": self.model,
                    "messages": full_messages,
                    "temperature": temperature,
                    "max_tokens": 4096,
                    "response_format": {"type": "json_object"},
                },
            )
            resp.raise_for_status()
            data = resp.json()
            try:
                return json.loads(data["choices"][0]["message"]["content"])
            except json.JSONDecodeError:
                return {"raw": data["choices"][0]["message"]["content"]}

    async def rag_query(
        self,
        query: str,
        context_docs: list[str],
        system_prompt: str = "",
    ) -> str:
        """基于 RAG 知识库的问答"""
        context_text = "\n\n---\n\n".join(context_docs)
        rag_prompt = f"请根据以下知识库内容回答用户问题：\n\n知识库内容：\n{context_text}\n\n用户问题：{query}\n\n请基于知识库给出准确、专业的回答。如果知识库中没有相关信息，请如实说明。"
        return await self.chat(
            messages=[{"role": "user", "content": rag_prompt}],
            system_prompt=system_prompt,
        )


# 全局单例
deepseek_service = DeepSeekService()
