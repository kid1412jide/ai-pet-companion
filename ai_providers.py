"""AI 提供商抽象层 — 支持 Ollama / OpenAI 兼容 / Anthropic / Gemini"""

import concurrent.futures
from abc import ABC, abstractmethod

REQUEST_TIMEOUT = 30  # 秒，统一请求超时时间


class AIProviderError(Exception):
    """AI 提供商统一异常"""


class AIProvider(ABC):
    """AI 提供商基类"""

    @abstractmethod
    def is_available(self) -> bool:
        ...

    @abstractmethod
    def send_message(self, messages: list[dict], system_prompt: str) -> str:
        ...

    @abstractmethod
    def list_models(self) -> list[str]:
        ...

    @property
    @abstractmethod
    def display_name(self) -> str:
        ...


# ──────────────────── Ollama ────────────────────

class OllamaProvider(AIProvider):
    """本地 Ollama 提供商"""

    def __init__(self, base_url="http://localhost:11434", model="gemma4:e4b"):
        self.base_url = base_url
        self.model = model

    @property
    def display_name(self):
        return f"Ollama ({self.model})"

    def is_available(self):
        try:
            import ollama
            client = ollama.Client(host=self.base_url, timeout=REQUEST_TIMEOUT)
            client.list()
            return True
        except Exception:
            return False

    def send_message(self, messages, system_prompt):
        import ollama
        client = ollama.Client(host=self.base_url, timeout=REQUEST_TIMEOUT)
        full_messages = [{"role": "system", "content": system_prompt}, *messages]
        resp = client.chat(
            model=self.model,
            messages=full_messages,
            options={"temperature": 0.8, "num_predict": 100},
        )
        return resp["message"]["content"]

    def list_models(self):
        try:
            import ollama
            client = ollama.Client(host=self.base_url)
            resp = client.list()
            return [m["name"] for m in resp.get("models", [])]
        except Exception:
            return ["gemma4:e4b", "llama3.2", "qwen2.5:7b"]


# ──────────────────── OpenAI 兼容 ────────────────────

class OpenAICompatibleProvider(AIProvider):
    """OpenAI / DeepSeek / Moonshot / Qwen 等兼容 API"""

    DEFAULT_MODELS = [
        "gpt-4o-mini", "gpt-4o",
        "deepseek-chat", "deepseek-reasoner",
        "moonshot-v1-8k",
        "qwen-turbo", "qwen-plus",
    ]

    def __init__(self, base_url, api_key, model="gpt-4o-mini"):
        self.base_url = base_url
        self.api_key = api_key
        self.model = model

    @property
    def display_name(self):
        return f"OpenAI 兼容 ({self.model})"

    def _make_client(self):
        from openai import OpenAI
        return OpenAI(base_url=self.base_url, api_key=self.api_key, timeout=REQUEST_TIMEOUT)

    def is_available(self):
        try:
            client = self._make_client()
            client.models.list()
            return True
        except Exception:
            return False

    def send_message(self, messages, system_prompt):
        client = self._make_client()
        full_messages = [{"role": "system", "content": system_prompt}, *messages]
        resp = client.chat.completions.create(
            model=self.model,
            messages=full_messages,
            max_tokens=200,
            temperature=0.8,
        )
        return resp.choices[0].message.content

    def list_models(self):
        return list(self.DEFAULT_MODELS)


# ──────────────────── Anthropic ────────────────────

class AnthropicProvider(AIProvider):
    """Anthropic Claude API"""

    DEFAULT_MODELS = [
        "claude-sonnet-4-20250514",
        "claude-haiku-4-20250514",
    ]

    def __init__(self, api_key, model="claude-sonnet-4-20250514"):
        self.api_key = api_key
        self.model = model

    @property
    def display_name(self):
        return f"Claude ({self.model})"

    def _make_client(self):
        from anthropic import Anthropic
        return Anthropic(api_key=self.api_key, timeout=REQUEST_TIMEOUT)

    def is_available(self):
        try:
            client = self._make_client()
            client.messages.create(
                model=self.model, max_tokens=10,
                messages=[{"role": "user", "content": "hi"}],
            )
            return True
        except Exception:
            return False

    def send_message(self, messages, system_prompt):
        client = self._make_client()
        resp = client.messages.create(
            model=self.model,
            max_tokens=200,
            system=system_prompt,
            messages=messages,
        )
        return resp.content[0].text

    def list_models(self):
        return list(self.DEFAULT_MODELS)


# ──────────────────── Gemini ────────────────────

class GeminiProvider(AIProvider):
    """Google Gemini API"""

    DEFAULT_MODELS = [
        "gemini-2.0-flash",
        "gemini-2.5-flash",
        "gemini-2.5-pro",
    ]

    def __init__(self, api_key, model="gemini-2.0-flash"):
        self.api_key = api_key
        self.model = model

    @property
    def display_name(self):
        return f"Gemini ({self.model})"

    def is_available(self):
        try:
            from google import genai
            client = genai.Client(api_key=self.api_key)
            client.models.generate_content(
                model=self.model, contents="hi"
            )
            return True
        except Exception:
            return False

    def send_message(self, messages, system_prompt):
        from google import genai

        def _call():
            client = genai.Client(api_key=self.api_key)
            contents = []
            for msg in messages:
                role = "user" if msg["role"] == "user" else "model"
                contents.append({"role": role, "parts": [{"text": msg["content"]}]})
            resp = client.models.generate_content(
                model=self.model,
                contents=contents,
                config=genai.types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    max_output_tokens=200,
                    temperature=0.8,
                ),
            )
            return resp.text

        # Gemini SDK 不支持 client 级超时，用线程强制超时
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(_call)
            try:
                return future.result(timeout=REQUEST_TIMEOUT)
            except concurrent.futures.TimeoutError:
                future.cancel()
                raise TimeoutError(f"Gemini 请求超时（{REQUEST_TIMEOUT}秒）")

    def list_models(self):
        return list(self.DEFAULT_MODELS)


# ──────────────────── 工厂方法 ────────────────────

def create_provider(config) -> AIProvider:
    """根据 AppConfig 创建对应的 Provider 实例"""
    provider_name = config.provider
    pcfg = config.get_provider_config(provider_name)

    if provider_name == "ollama":
        return OllamaProvider(
            base_url=pcfg.get("base_url", "http://localhost:11434"),
            model=pcfg.get("model", "gemma4:e4b"),
        )
    elif provider_name == "openai_compatible":
        return OpenAICompatibleProvider(
            base_url=pcfg.get("base_url", "https://api.openai.com/v1"),
            api_key=pcfg.get("api_key", ""),
            model=pcfg.get("model", "gpt-4o-mini"),
        )
    elif provider_name == "anthropic":
        return AnthropicProvider(
            api_key=pcfg.get("api_key", ""),
            model=pcfg.get("model", "claude-sonnet-4-20250514"),
        )
    elif provider_name == "gemini":
        return GeminiProvider(
            api_key=pcfg.get("api_key", ""),
            model=pcfg.get("model", "gemini-2.0-flash"),
        )
    else:
        return OllamaProvider()
