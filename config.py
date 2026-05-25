"""应用配置模块 — AI 提供商设置持久化"""

import json
import os

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ai_config.json")

DEFAULT_CONFIG = {
    "provider": "ollama",
    "ollama": {
        "base_url": "http://localhost:11434",
        "model": "gemma4:e4b",
    },
    "openai_compatible": {
        "base_url": "https://api.openai.com/v1",
        "api_key": "",
        "model": "gpt-4o-mini",
    },
    "anthropic": {
        "api_key": "",
        "model": "claude-sonnet-4-20250514",
    },
    "gemini": {
        "api_key": "",
        "model": "gemini-2.0-flash",
    },
}

PROVIDER_NAMES = {
    "ollama": "Ollama (本地)",
    "openai_compatible": "OpenAI 兼容",
    "anthropic": "Anthropic Claude",
    "gemini": "Google Gemini",
}


class AppConfig:
    """应用配置管理"""

    def __init__(self):
        self._data = {}
        self.load()

    def load(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
            except (json.JSONDecodeError, IOError):
                self._data = {}
        # 补全缺失的默认值
        for key, val in DEFAULT_CONFIG.items():
            if key not in self._data:
                self._data[key] = val if not isinstance(val, dict) else dict(val)
            elif isinstance(val, dict):
                for k, v in val.items():
                    self._data[key].setdefault(k, v)

    def save(self):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    @property
    def provider(self) -> str:
        return self._data.get("provider", "ollama")

    @provider.setter
    def provider(self, value: str):
        self._data["provider"] = value

    def get_provider_config(self, provider_name: str = None) -> dict:
        name = provider_name or self.provider
        return self._data.get(name, {})
