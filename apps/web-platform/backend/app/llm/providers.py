from abc import ABC, abstractmethod
import os
import requests
import time
from typing import Optional


def _provider_timeout(default: float = 18.0) -> float:
    raw = clean_env_value("LLM_PROVIDER_TIMEOUT_SECONDS")
    if raw:
        try:
            return max(5.0, float(raw))
        except ValueError:
            pass
    return default


def clean_env_value(name: str) -> Optional[str]:
    value = os.getenv(name)
    if value is None:
        return None
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1].strip()
    return value or None


def resolve_provider_key(provider_env_name: str, role: str = "admin") -> Optional[str]:
    normalized_role = (role or "").strip().lower()
    candidates = []
    if normalized_role in {"user", "admin"}:
        candidates.append(f"{normalized_role.upper()}_{provider_env_name}")
    candidates.append(provider_env_name)

    for env_name in candidates:
        value = clean_env_value(env_name)
        if value:
            return value
    return None


class LLMProvider(ABC):
    @abstractmethod
    def generate(self, prompt: str, **kwargs) -> str:
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        pass

class GeminiProvider(LLMProvider):
    def __init__(self, model: Optional[str] = None, api_key: Optional[str] = None, role: str = "admin"):
        self.model = model or clean_env_value("GEMINI_MODEL_NAME") or clean_env_value("GEMINI_MODEL") or "gemini-2.5-flash"
        self.api_key = api_key or resolve_provider_key("GEMINI_API_KEY", role)
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    def generate(self, prompt: str, **kwargs) -> str:
        if not self.is_available():
            raise Exception("Gemini API key missing")
        
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        # Gemini API keys are API keys, not OAuth bearer tokens. Send them only
        # through Google's documented x-goog-api-key header to avoid conflicting
        # authentication mechanisms and leaking the key in the request URL.
        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
            "User-Agent": "LogixaFlow/1.0",
        }
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
        
        resp = requests.post(url, json=payload, headers=headers, timeout=_provider_timeout())
        resp.raise_for_status()
        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

class OpenRouterProvider(LLMProvider):
    DEFAULT_FREE_FALLBACKS = (
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "google/gemma-4-31b-it:free",
        "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
        "openrouter/free",
    )

    def __init__(self, model: Optional[str] = None, api_key: Optional[str] = None, role: str = "admin"):
        requested_model = (model or "").strip()
        # Never send a paid model ID through this provider. The free router is
        # always zero-priced and automatically selects a currently available
        # free chat model; explicit :free variants are also zero-priced.
        if requested_model == "openrouter/free" or requested_model.endswith(":free"):
            self.model = requested_model
        elif not requested_model:
            env_model = clean_env_value("OPENROUTER_MODEL_NAME") or clean_env_value("OPENROUTER_LLAMA_MODEL") or ""
            self.model = env_model if (env_model == "openrouter/free" or env_model.endswith(":free")) else "openrouter/free"
        else:
            self.model = "openrouter/free"
        self.api_key = api_key or resolve_provider_key("OPENROUTER_API_KEY", role)
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    def generate(self, prompt: str, **kwargs) -> str:
        if not self.is_available():
            raise Exception("OpenRouter API key missing")
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "LogixaFlow/1.0",
            "HTTP-Referer": "https://logixa-flow.vercel.app",
            "X-Title": "Logixa Flow",
        }
        candidates = [self.model] + [m for m in self.DEFAULT_FREE_FALLBACKS if m != self.model]
        max_total = clean_env_value("OPENROUTER_MAX_TOTAL_SECONDS")
        try:
            budget_seconds = max(8.0, float(max_total)) if max_total else 22.0
        except ValueError:
            budget_seconds = 22.0
        deadline = time.monotonic() + budget_seconds
        per_req_timeout = min(_provider_timeout(), 14.0)
        last_exc: Optional[Exception] = None
        for idx, candidate in enumerate(candidates):
            if idx > 0 and time.monotonic() >= deadline:
                break
            try:
                payload = {
                    "model": candidate,
                    "messages": [{"role": "user", "content": prompt}],
                }
                resp = requests.post(url, json=payload, headers=headers, timeout=per_req_timeout)
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                if content:
                    self.model = candidate
                    return content
            except Exception as exc:
                last_exc = exc
                continue
        if last_exc:
            raise last_exc
        raise Exception("OpenRouter free tier returned empty response")

class GroqProvider(LLMProvider):
    def __init__(self, model: Optional[str] = None, api_key: Optional[str] = None, role: str = "admin"):
        env_model = clean_env_value("GROQ_MODEL_NAME") or clean_env_value("GROQ_MODEL")
        chosen = model or env_model or "qwen/qwen3.8-27b"
        if chosen == "llama-3.3-70b-versatile":
            chosen = "qwen/qwen3.8-27b"
        self.model = chosen
        self.api_key = api_key or resolve_provider_key("GROQ_API_KEY", role)
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    def generate(self, prompt: str, **kwargs) -> str:
        if not self.is_available():
            raise Exception("Groq API key missing")
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "LogixaFlow/1.0",
        }
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}]
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=_provider_timeout())
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

class FallbackLocalProvider(LLMProvider):
    def is_available(self) -> bool:
        return True
    
    def generate(self, prompt: str, **kwargs) -> str:
        return "[Fallback Local Model] This is a simulated backend response. Add a valid GEMINI_API_KEY, OPENROUTER_API_KEY, or GROQ_API_KEY to the backend environment and redeploy to enable real AI responses."
        
class CerebrasProvider(LLMProvider):
    def __init__(self, model: Optional[str] = None, api_key: Optional[str] = None, role: str = "admin"):
        self.model = model or clean_env_value("CEREBRAS_MODEL") or "gpt-oss-120b"
        self.api_key = api_key or resolve_provider_key("CEREBRAS_API_KEY", role)
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    def generate(self, prompt: str, **kwargs) -> str:
        if not self.is_available():
            raise Exception("Cerebras API key missing")
        url = "https://api.cerebras.ai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}]
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=_provider_timeout())
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]


class MistralProvider(LLMProvider):
    def __init__(self, model: Optional[str] = None, api_key: Optional[str] = None, role: str = "admin"):
        self.model = model or clean_env_value("MISTRAL_MODEL") or "mistral-small-latest"
        self.api_key = api_key or resolve_provider_key("MISTRAL_API_KEY", role)
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    def generate(self, prompt: str, **kwargs) -> str:
        if not self.is_available():
            raise Exception("Mistral API key missing")
        url = "https://api.mistral.ai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}]
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=_provider_timeout())
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]


class CohereProvider(LLMProvider):
    def __init__(self, model: Optional[str] = None, api_key: Optional[str] = None, role: str = "admin"):
        raw_model = model or clean_env_value("COHERE_MODEL_NAME") or clean_env_value("COHERE_MODEL") or "command-a-03-2025"
        self.model = "command-a-03-2025" if raw_model in {"command-r-plus", "command-r-08-2024"} else raw_model
        self.api_key = api_key or resolve_provider_key("COHERE_API_KEY", role)
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    def generate(self, prompt: str, **kwargs) -> str:
        if not self.is_available():
            raise Exception("Cohere API key missing")
        url = "https://api.cohere.com/v2/chat"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "LogixaFlow/1.0",
        }
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}]
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=_provider_timeout())
        resp.raise_for_status()
        data = resp.json()
        parts = data.get("message", {}).get("content", [])
        if isinstance(parts, list) and parts:
            text = parts[0].get("text")
            if text:
                return text
        return data["choices"][0]["message"]["content"]


class CloudflareAIProvider(LLMProvider):
    def __init__(
        self,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        account_id: Optional[str] = None,
        role: str = "admin",
    ):
        self.model = model or clean_env_value("CLOUDFLARE_AI_MODEL") or "@cf/meta/llama-3.1-8b-instruct"
        self.api_key = (
            api_key
            or resolve_provider_key("CLOUDFLARE_AI_API_TOKEN", role)
            or resolve_provider_key("CLOUDFLARE_API_TOKEN", role)
            or resolve_provider_key("CLOUDFLARE_API_KEY", role)
        )
        self.account_id = account_id or clean_env_value("CLOUDFLARE_ACCOUNT_ID")

    def is_available(self) -> bool:
        return bool(self.api_key and self.account_id)

    def generate(self, prompt: str, **kwargs) -> str:
        if not self.is_available():
            raise Exception("Cloudflare AI credentials missing")
        url = f"https://api.cloudflare.com/client/v4/accounts/{self.account_id}/ai/run/{self.model}"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "LogixaFlow/1.0",
        }
        payload = {"messages": [{"role": "user", "content": prompt}]}
        resp = requests.post(url, json=payload, headers=headers, timeout=_provider_timeout())
        resp.raise_for_status()
        data = resp.json()
        result = data.get("result") or {}
        text = result.get("response") or result.get("output_text")
        if not text:
            raise Exception("Cloudflare AI returned empty response")
        return text


class NvidiaNimProvider(LLMProvider):
    def __init__(self, model: Optional[str] = None, api_key: Optional[str] = None, role: str = "admin"):
        self.model = model or clean_env_value("NVIDIA_NIM_MODEL") or "meta/llama-3.1-8b-instruct"
        self.api_key = api_key or resolve_provider_key("NVIDIA_NIM_API_KEY", role)
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    def generate(self, prompt: str, **kwargs) -> str:
        if not self.is_available():
            raise Exception("NVIDIA NIM API key missing")
        url = "https://integrate.api.nvidia.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}]
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=_provider_timeout())
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
