"""Zero-dependency multi-provider LLM client with automatic deterministic fallback.

Supports Anthropic Claude, OpenAI, and Google Gemini via Python's stdlib urllib so
the suite runs out of the box with zero pip dependencies. Every agent computes all
scores, graphs, and financial math deterministically in Python, and optionally calls
an LLM to sharpen executive prose, ghostwritten messages, and objection handling.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Optional


@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str
    used_live_llm: bool


class LLMClient:
    """Routes prompts to Anthropic, OpenAI, Gemini, or deterministic fallback."""

    def __init__(self, provider: Optional[str] = None, timeout: int = 30) -> None:
        self.timeout = timeout
        requested = (provider or os.getenv("GTM_LLM_PROVIDER", "auto")).lower().strip()
        self.anthropic_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
        self.openai_key = os.getenv("OPENAI_API_KEY", "").strip()
        self.gemini_key = os.getenv("GEMINI_API_KEY", "").strip()

        if requested == "offline":
            self.provider = "offline"
        elif requested in {"anthropic", "openai", "gemini"}:
            self.provider = requested
        else:
            if self.anthropic_key:
                self.provider = "anthropic"
            elif self.openai_key:
                self.provider = "openai"
            elif self.gemini_key:
                self.provider = "gemini"
            else:
                self.provider = "offline"

    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        fallback_fn: Callable[[], str],
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> LLMResponse:
        """Execute a live LLM call when configured; fall back cleanly on offline/error."""
        if self.provider == "offline":
            return LLMResponse(
                text=fallback_fn(),
                provider="deterministic-engine",
                model="local-rule-synthesizer",
                used_live_llm=False,
            )

        try:
            if self.provider == "anthropic" and self.anthropic_key:
                return self._call_anthropic(system_prompt, user_prompt, temperature, max_tokens)
            if self.provider == "openai" and self.openai_key:
                return self._call_openai(system_prompt, user_prompt, temperature, max_tokens)
            if self.provider == "gemini" and self.gemini_key:
                return self._call_gemini(system_prompt, user_prompt, temperature, max_tokens)
        except Exception:
            pass

        return LLMResponse(
            text=fallback_fn(),
            provider="deterministic-engine",
            model="local-rule-synthesizer",
            used_live_llm=False,
        )

    def _post_json(self, url: str, headers: dict[str, str], payload: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _call_anthropic(
        self, system_prompt: str, user_prompt: str, temperature: float, max_tokens: int
    ) -> LLMResponse:
        model = os.getenv("GTM_ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
        data = self._post_json(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": self.anthropic_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            payload={
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            },
        )
        blocks = data.get("content", [])
        text = "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
        return LLMResponse(text=text, provider="anthropic", model=model, used_live_llm=True)

    def _call_openai(
        self, system_prompt: str, user_prompt: str, temperature: float, max_tokens: int
    ) -> LLMResponse:
        model = os.getenv("GTM_OPENAI_MODEL", "gpt-4o")
        data = self._post_json(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {self.openai_key}",
                "Content-Type": "application/json",
            },
            payload={
                "model": model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
        )
        text = data["choices"][0]["message"]["content"].strip()
        return LLMResponse(text=text, provider="openai", model=model, used_live_llm=True)

    def _call_gemini(
        self, system_prompt: str, user_prompt: str, temperature: float, max_tokens: int
    ) -> LLMResponse:
        model = os.getenv("GTM_GEMINI_MODEL", "gemini-2.5-flash")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={self.gemini_key}"
        )
        data = self._post_json(
            url,
            headers={"Content-Type": "application/json"},
            payload={
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"parts": [{"text": user_prompt}]}],
                "generationConfig": {
                    "temperature": temperature,
                    "maxOutputTokens": max_tokens,
                },
            },
        )
        parts = data["candidates"][0]["content"]["parts"]
        text = "\n".join(p.get("text", "") for p in parts).strip()
        return LLMResponse(text=text, provider="gemini", model=model, used_live_llm=True)
