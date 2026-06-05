"""应用配置模块 — AI 提供商设置持久化"""

import json
import os
import platform

APP_NAME = "aipet"
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
LEGACY_CONFIG_FILE = os.path.join(PROJECT_DIR, "ai_config.json")


def _user_config_dir():
    system = platform.system()
    if system == "Darwin":
        return os.path.join(
            os.path.expanduser("~"), "Library", "Application Support", APP_NAME
        )
    if system == "Windows":
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
        return os.path.join(base, APP_NAME)
    base = os.environ.get("XDG_CONFIG_HOME", os.path.join(os.path.expanduser("~"), ".config"))
    return os.path.join(base, APP_NAME)


CONFIG_FILE = os.path.join(_user_config_dir(), "ai_config.json")

DEFAULT_CONFIG = {
    "provider": "openai_compatible",
    "ollama": {
        "base_url": "http://localhost:11434",
        "model": "qwen3.5:0.8b",
    },
    "openai_compatible": {
        "preset": "siliconflow_qwen3_8b",
        "base_url": "https://api.siliconflow.com/v1",
        "api_key": "",
        "model": "Qwen/Qwen3-8B",
    },
    "anthropic": {
        "api_key": "",
        "model": "claude-sonnet-4-20250514",
    },
    "gemini": {
        "api_key": "",
        "model": "gemini-2.0-flash",
    },
    "mimo": {
        "api_key": "",
        "model": "mimo-v2-flash",
    },
}

PROVIDER_NAMES = {
    "ollama": "Ollama (本地)",
    "openai_compatible": "云端 OpenAI 兼容",
    "anthropic": "Anthropic Claude",
    "gemini": "Google Gemini",
    "mimo": "小米 MiMo",
}

CLOUD_MODEL_PRESETS = {
    "siliconflow_qwen3_8b": {
        "label": "硅基流动 Qwen3 8B",
        "base_url": "https://api.siliconflow.com/v1",
        "model": "Qwen/Qwen3-8B",
        "description": "中文能力更稳，适合默认云端体验。",
    },
    "siliconflow_qwen25_7b": {
        "label": "硅基流动 Qwen2.5 7B",
        "base_url": "https://api.siliconflow.com/v1",
        "model": "Qwen/Qwen2.5-7B-Instruct",
        "description": "开源中文模型，适合轻量聊天和低成本部署。",
    },
    "siliconflow_deepseek_r1_qwen7b": {
        "label": "硅基流动 DeepSeek R1 Qwen 7B",
        "base_url": "https://api.siliconflow.com/v1",
        "model": "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B",
        "description": "推理型开源模型，宠物闲聊可用但可能回复偏长。",
    },
    "aliyun_bailian_qwen_turbo": {
        "label": "阿里百炼 Qwen Turbo",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-turbo",
        "description": "阿里云百炼 OpenAI 兼容接口，通常有新用户免费额度。",
    },
    "zhipu_glm_flash": {
        "label": "智谱 GLM Flash",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4-flash",
        "description": "智谱开放平台 OpenAI 兼容接口，中文短对话友好。",
    },
}

CLOUD_PRESET_LABELS = {
    preset["label"]: key for key, preset in CLOUD_MODEL_PRESETS.items()
}


class AppConfig:
    """应用配置管理"""

    def __init__(self):
        self._data = {}
        self.load()

    def load(self):
        config_path = CONFIG_FILE if os.path.exists(CONFIG_FILE) else LEGACY_CONFIG_FILE
        if os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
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
        self._migrate_legacy_defaults()

    def _migrate_legacy_defaults(self):
        """旧版本默认使用本地 Ollama；未手动改过时迁移到云端预设。"""
        ollama_cfg = self._data.get("ollama", {})
        old_default_models = {"gemma4:e4b", "qwen3.5:0.8b"}
        if self._data.get("provider") == "ollama" and ollama_cfg.get("model") in old_default_models:
            self._data["provider"] = "openai_compatible"

    def save(self):
        os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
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
