"""LLM provider abstraction layer.

Supports Ollama (local), Anthropic, and OpenAI via sync httpx.Client.
All providers implement LLMProvider ABC with a single `chat(prompt)` method.
"""

from __future__ import annotations

import shutil
import subprocess
from abc import ABC, abstractmethod

import httpx
import psutil


# ---------------------------------------------------------------------------
# Base ABC
# ---------------------------------------------------------------------------

class LLMProvider(ABC):
    """Abstract base for all LLM providers. Sync only — CLI is blocking."""

    @abstractmethod
    def chat(self, prompt: str) -> str:
        """Send prompt, return response text."""


# ---------------------------------------------------------------------------
# Ollama (local)
# ---------------------------------------------------------------------------

class OllamaProvider(LLMProvider):
    """Talks to a locally running Ollama daemon via HTTP."""

    BASE_URL = "http://localhost:11434"

    def __init__(self, model: str) -> None:
        self.model = model
        self._client = httpx.Client(base_url=self.BASE_URL, timeout=30)

    def chat(self, prompt: str) -> str:
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "keep_alive": "30m",
        }
        resp = self._client.post("/api/chat", json=payload)
        resp.raise_for_status()
        return resp.json()["message"]["content"]

    @classmethod
    def is_available(cls) -> bool:
        """True if Ollama daemon is reachable."""
        try:
            with httpx.Client(base_url=cls.BASE_URL, timeout=3) as c:
                c.get("/api/tags").raise_for_status()
            return True
        except Exception:
            return False

    @classmethod
    def is_installed(cls) -> bool:
        """True if ollama binary exists on PATH."""
        return shutil.which("ollama") is not None

    @classmethod
    def list_models(cls) -> list[str]:
        """Return list of locally available model names."""
        try:
            with httpx.Client(base_url=cls.BASE_URL, timeout=5) as c:
                data = c.get("/api/tags").json()
            return [m["name"] for m in data.get("models", [])]
        except Exception:
            return []

    @classmethod
    def pull_model(cls, name: str) -> None:
        """Pull a model via `ollama pull <name>` (blocking)."""
        subprocess.run(["ollama", "pull", name], check=True)


# ---------------------------------------------------------------------------
# Anthropic
# ---------------------------------------------------------------------------

class AnthropicProvider(LLMProvider):
    """Anthropic Messages API via direct httpx (no SDK dependency)."""

    BASE_URL = "https://api.anthropic.com"
    API_VERSION = "2023-06-01"

    def __init__(self, api_key: str, model: str = "claude-3-haiku-20240307") -> None:
        self.model = model
        self._client = httpx.Client(
            base_url=self.BASE_URL,
            headers={
                "x-api-key": api_key,
                "anthropic-version": self.API_VERSION,
                "content-type": "application/json",
            },
            timeout=60,
        )

    def chat(self, prompt: str) -> str:
        payload = {
            "model": self.model,
            "max_tokens": 4096,
            "messages": [{"role": "user", "content": prompt}],
        }
        resp = self._client.post("/v1/messages", json=payload)
        resp.raise_for_status()
        return resp.json()["content"][0]["text"]


# ---------------------------------------------------------------------------
# OpenAI
# ---------------------------------------------------------------------------

class OpenAIProvider(LLMProvider):
    """OpenAI Chat Completions API via direct httpx (no SDK dependency)."""

    BASE_URL = "https://api.openai.com"

    def __init__(self, api_key: str, model: str = "gpt-4o-mini") -> None:
        self.model = model
        self._client = httpx.Client(
            base_url=self.BASE_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=60,
        )

    def chat(self, prompt: str) -> str:
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
        }
        resp = self._client.post("/v1/chat/completions", json=payload)
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]


# ---------------------------------------------------------------------------
# RAM helpers
# ---------------------------------------------------------------------------

def get_ram_gb() -> float:
    """Return total system RAM in gigabytes."""
    return psutil.virtual_memory().total / (1024 ** 3)


def recommend_model(ram_gb: float) -> str:
    """Suggest an Ollama model name based on available RAM (per PRD spec)."""
    if ram_gb >= 16:
        return "qwen2.5:14b" if ram_gb >= 20 else "qwen2.5:7b"
    if ram_gb >= 8:
        return "llama3.2:3b"
    return "gemma3:1b"


# Model menu for bd init display
MODEL_OPTIONS = [
    {"name": "Gemma 3 1B", "model": "gemma3:1b", "desc": "nhanh nhat, nhe nhat", "ram": "< 4GB RAM"},
    {"name": "Llama 3.2 3B", "model": "llama3.2:3b", "desc": "nhe, on dinh", "ram": "8GB RAM"},
    {"name": "Qwen 2.5 7B", "model": "qwen2.5:7b", "desc": "balanced", "ram": "16GB RAM"},
    {"name": "Qwen 2.5 14B", "model": "qwen2.5:14b", "desc": "chat luong cao", "ram": "16GB+ RAM"},
]


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def create_provider(config: dict) -> LLMProvider:
    """Instantiate the correct LLMProvider from a config dict.

    Config keys:
      provider  — "ollama" | "anthropic" | "openai"
      model     — model name (optional fallback to defaults)
      api_key   — required for cloud providers
    """
    provider = config.get("provider", "ollama").lower()

    if provider == "ollama":
        model = config.get("model", recommend_model(get_ram_gb()))
        return OllamaProvider(model=model)

    if provider == "anthropic":
        api_key = config["api_key"]
        model = config.get("model", "claude-3-haiku-20240307")
        return AnthropicProvider(api_key=api_key, model=model)

    if provider == "openai":
        api_key = config["api_key"]
        model = config.get("model", "gpt-4o-mini")
        return OpenAIProvider(api_key=api_key, model=model)

    raise ValueError(f"Unknown provider: {provider!r}. Choose ollama, anthropic, or openai.")
