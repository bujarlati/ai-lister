"""LLM 提供方抽象：默认走 OpenAI 兼容协议（通义千问 / Gemini / OpenAI / 其他兼容服务均可）。"""
from __future__ import annotations

import base64
import json
import mimetypes
import re
from pathlib import Path

import httpx

from ..config import settings


def _image_to_data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    b64 = base64.b64encode(path.read_bytes()).decode()
    return f"data:{mime};base64,{b64}"


def _extract_json(text: str) -> dict:
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"模型未返回 JSON：{text[:200]}")
    return json.loads(text[start : end + 1])


class OpenAICompatibleProvider:
    def __init__(self, base_url: str, api_key: str, model: str, timeout: int = 120):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def chat_json(self, system: str, user_text: str, images: list[Path] | None = None) -> dict:
        content: list[dict] = [{"type": "text", "text": user_text}]
        for img in images or []:
            content.append({"type": "image_url", "image_url": {"url": _image_to_data_url(img)}})

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": content},
            ],
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        with httpx.Client(timeout=self.timeout) as client:
            r = client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
            if r.status_code == 400 and "response_format" in r.text:
                payload.pop("response_format")  # 部分模型不支持 json 模式
                r = client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
            r.raise_for_status()
            text = r.json()["choices"][0]["message"]["content"]
        return _extract_json(text)


def get_provider() -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(
        settings.ai_base_url, settings.ai_api_key, settings.ai_model, settings.ai_timeout
    )
