from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Generic, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app import config

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


@dataclass
class LLMCallMeta:
    provider: str
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: float = 0.0
    est_cost_usd: float = 0.0
    from_cache: bool = False
    fallback_reason: str | None = None
    schema_failed: bool = False
    used_fallback: bool = False
    attempts: int = 1


@dataclass
class LLMResult(Generic[T]):
    data: T
    meta: LLMCallMeta


@dataclass
class ToolChatResult:
    content: str
    tool_calls: list[dict[str, Any]]
    meta: LLMCallMeta


class SchemaValidationFailure(Exception):
    """Raised when an LLM returned invalid JSON or failed Pydantic schema validation."""


class LLMProvider(ABC):
    name: str
    model: str

    @abstractmethod
    def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system_prompt: str = "",
        timeout: float | None = None,
    ) -> LLMResult[T]:
        """Generate a response validated against a Pydantic schema."""

    def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        timeout: float | None = None,
    ) -> ToolChatResult:
        raise NotImplementedError("Tool chat not implemented on this provider")


class ReplayCache:
    """Hash-keyed JSON cache so recorded dev runs replay deterministically offline."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._lock = threading.RLock()
        self._store: dict[str, dict[str, Any]] = {}
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self._store = raw
            except Exception:
                self._store = {}

    @staticmethod
    def make_key(provider: str, model: str, schema_name: str, system_prompt: str, prompt: str) -> str:
        payload = f"{provider}|{model}|{schema_name}|{system_prompt}|{prompt}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]

    def get(self, key: str) -> dict[str, Any] | None:
        with self._lock:
            return self._store.get(key)

    def put(self, key: str, entry: dict[str, Any]) -> None:
        with self._lock:
            self._store[key] = entry
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._store, indent=2, ensure_ascii=False), encoding="utf-8")


class OllamaProvider(LLMProvider):
    """Local-first Ollama provider using native JSON-schema `format` and keep_alive."""

    name = "ollama"

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        keep_alive: str | None = None,
        num_ctx: int | None = None,
        num_predict: int | None = None,
    ) -> None:
        self.base_url = (base_url or config.OLLAMA_BASE_URL).rstrip("/")
        self.model = model or config.OLLAMA_MODEL
        self.timeout = timeout or config.LLM_TIMEOUT_SECONDS
        self.keep_alive = keep_alive or config.OLLAMA_KEEP_ALIVE
        self.num_ctx = num_ctx or config.OLLAMA_NUM_CTX
        self.num_predict = num_predict or config.OLLAMA_NUM_PREDICT

    def warm_up(self, timeout: float | None = None) -> float:
        """Load the model into memory once so live counter calls avoid cold-start penalty."""
        t0 = time.perf_counter()
        req_body = {
            "model": self.model,
            "messages": [{"role": "user", "content": "ok"}],
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {"temperature": 0.0, "num_ctx": 128, "num_predict": 1},
        }
        with httpx.Client(timeout=timeout or self.timeout) as client:
            resp = client.post(f"{self.base_url}/api/chat", json=req_body)
            resp.raise_for_status()
        return round((time.perf_counter() - t0) * 1000.0, 2)

    def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system_prompt: str = "",
        timeout: float | None = None,
    ) -> LLMResult[T]:
        t0 = time.perf_counter()
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        req_body = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "keep_alive": self.keep_alive,
            "format": schema.model_json_schema(),
            "options": {
                "temperature": 0.0,
                "num_ctx": self.num_ctx,
                "num_predict": self.num_predict,
            },
        }
        req_timeout = timeout or self.timeout
        with httpx.Client(timeout=req_timeout) as client:
            resp = client.post(f"{self.base_url}/api/chat", json=req_body)
            resp.raise_for_status()
            body = resp.json()

        raw_text = body.get("message", {}).get("content", "")
        try:
            parsed = schema.model_validate_json(raw_text)
        except ValidationError as exc:
            raise SchemaValidationFailure(f"Invalid schema JSON from {self.model}: {exc}") from exc

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        tokens_in = int(body.get("prompt_eval_count", 0))
        tokens_out = int(body.get("eval_count", 0))

        return LLMResult(
            data=parsed,
            meta=LLMCallMeta(
                provider=self.name,
                model=self.model,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                latency_ms=latency_ms,
                est_cost_usd=0.0,
            ),
        )

    def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        timeout: float | None = None,
    ) -> ToolChatResult:
        t0 = time.perf_counter()
        req_body = {
            "model": self.model,
            "messages": messages,
            "tools": tools,
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {"temperature": 0.0, "num_ctx": self.num_ctx, "num_predict": self.num_predict},
        }
        with httpx.Client(timeout=timeout or self.timeout) as client:
            resp = client.post(f"{self.base_url}/api/chat", json=req_body)
            resp.raise_for_status()
            body = resp.json()

        msg = body.get("message", {})
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return ToolChatResult(
            content=msg.get("content", "") or "",
            tool_calls=msg.get("tool_calls", []) or [],
            meta=LLMCallMeta(
                provider=self.name,
                model=self.model,
                tokens_in=int(body.get("prompt_eval_count", 0)),
                tokens_out=int(body.get("eval_count", 0)),
                latency_ms=latency_ms,
                est_cost_usd=0.0,
            ),
        )


def _strip_additional_props(node: Any) -> Any:
    """Gemini responseJsonSchema rejects unsupported JSON Schema keys."""
    if isinstance(node, dict):
        return {
            k: _strip_additional_props(v)
            for k, v in node.items()
            if k not in {"additionalProperties", "$schema", "title", "default"}
        }
    if isinstance(node, list):
        return [_strip_additional_props(i) for i in node]
    return node


class GeminiProvider(LLMProvider):
    """Optional Tier 3 cloud provider via Gemini REST JSON-schema output."""

    name = "gemini"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else config.GEMINI_API_KEY
        self.model = model or config.GEMINI_MODEL
        self.timeout = timeout or config.LLM_TIMEOUT_SECONDS

    def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system_prompt: str = "",
        timeout: float | None = None,
    ) -> LLMResult[T]:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY not configured")
        t0 = time.perf_counter()
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        json_schema = _strip_additional_props(schema.model_json_schema())
        payload: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.0,
                "responseMimeType": "application/json",
                "responseJsonSchema": json_schema,
            },
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        with httpx.Client(timeout=timeout or self.timeout) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            body = resp.json()

        candidates = body.get("candidates", [])
        text = candidates[0]["content"]["parts"][0]["text"]
        try:
            parsed = schema.model_validate_json(text)
        except ValidationError as exc:
            raise SchemaValidationFailure(f"Invalid schema JSON from {self.model}: {exc}") from exc

        usage = body.get("usageMetadata", {})
        tokens_in = int(usage.get("promptTokenCount", 0))
        tokens_out = int(usage.get("candidatesTokenCount", 0))
        est_cost = round((tokens_in * 0.15 + tokens_out * 0.60) / 1_000_000, 6)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        return LLMResult(
            data=parsed,
            meta=LLMCallMeta(
                provider=self.name,
                model=self.model,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                latency_ms=latency_ms,
                est_cost_usd=est_cost,
            ),
        )


class OpenAICompatibleProvider(LLMProvider):
    """Optional OpenAI-compatible provider supporting JSON mode."""

    name = "openai"

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
    ) -> None:
        self.base_url = (base_url or config.OPENAI_BASE_URL).rstrip("/")
        self.api_key = api_key if api_key is not None else config.OPENAI_API_KEY
        self.model = model or config.OPENAI_MODEL
        self.timeout = timeout or config.LLM_TIMEOUT_SECONDS

    def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system_prompt: str = "",
        timeout: float | None = None,
    ) -> LLMResult[T]:
        if not self.base_url or not self.api_key:
            raise RuntimeError("OpenAI-compatible endpoint/key not configured")
        t0 = time.perf_counter()
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        req = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        with httpx.Client(timeout=timeout or self.timeout) as client:
            resp = client.post(f"{self.base_url}/chat/completions", json=req, headers=headers)
            resp.raise_for_status()
            body = resp.json()

        raw_text = body["choices"][0]["message"]["content"]
        try:
            parsed = schema.model_validate_json(raw_text)
        except ValidationError as exc:
            raise SchemaValidationFailure(f"Invalid schema JSON from {self.model}: {exc}") from exc

        usage = body.get("usage", {})
        tokens_in = int(usage.get("prompt_tokens", 0))
        tokens_out = int(usage.get("completion_tokens", 0))
        est_cost = round((tokens_in * 0.15 + tokens_out * 0.60) / 1_000_000, 6)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return LLMResult(
            data=parsed,
            meta=LLMCallMeta(
                provider=self.name,
                model=self.model,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                latency_ms=latency_ms,
                est_cost_usd=est_cost,
            ),
        )


class DeterministicFallback(LLMProvider):
    """Zero-network deterministic provider used when LLM_MODE=off or upstream fails."""

    name = "fallback"
    model = "deterministic-v1"

    def __init__(self, resolver: Callable[[], BaseModel] | None = None) -> None:
        self._resolver = resolver

    def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system_prompt: str = "",
        timeout: float | None = None,
    ) -> LLMResult[T]:
        t0 = time.perf_counter()
        if self._resolver is None:
            raise RuntimeError("No deterministic resolver registered")
        obj = self._resolver()
        validated = schema.model_validate(obj)
        return LLMResult(
            data=validated,
            meta=LLMCallMeta(
                provider=self.name,
                model=self.model,
                tokens_in=0,
                tokens_out=0,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                est_cost_usd=0.0,
                used_fallback=True,
            ),
        )


class LLMGateway:
    """
    Central gateway enforcing:
    - LLM_MODE = live | replay | off
    - Retries with backoff + hard timeout
    - Pydantic schema validation
    - Optional Tier 3 cloud escalation (Gemini)
    - Deterministic fallback guarantee + failure telemetry
    """

    def __init__(
        self,
        primary: LLMProvider | None = None,
        tier3: LLMProvider | None = None,
        cache: ReplayCache | None = None,
        mode: str | None = None,
        max_retries: int = 1,
        read_cache_in_live: bool = False,
    ) -> None:
        self.primary = primary or OllamaProvider()
        self.tier3 = tier3
        self.cache = cache or ReplayCache(config.LLM_CACHE_PATH)
        self.mode = (mode or config.LLM_MODE).lower()
        self.max_retries = max_retries
        self.read_cache_in_live = read_cache_in_live

    def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        fallback_fn: Callable[[], T],
        system_prompt: str = "",
        timeout: float | None = None,
        use_tier3: bool = False,
    ) -> LLMResult[T]:
        mode = self.mode

        if mode == "off":
            t0 = time.perf_counter()
            data = fallback_fn()
            return LLMResult(
                data=data,
                meta=LLMCallMeta(
                    provider="fallback",
                    model="deterministic-v1",
                    latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    fallback_reason="LLM_MODE=off",
                    used_fallback=True,
                ),
            )

        provider = self.tier3 if (use_tier3 and self.tier3 is not None) else self.primary
        cache_key = ReplayCache.make_key(
            provider.name, provider.model, schema.__name__, system_prompt, prompt
        )

        if mode == "replay" or (mode == "live" and self.read_cache_in_live):
            cached = self.cache.get(cache_key)
            if cached is not None:
                try:
                    data = schema.model_validate(cached["data"])
                    meta = LLMCallMeta(**cached["meta"], from_cache=True)
                    return LLMResult(data=data, meta=meta)
                except Exception as exc:
                    logger.warning("Replay cache validation failed: %s", exc)
            if mode == "replay":
                t0 = time.perf_counter()
                data = fallback_fn()
                return LLMResult(
                    data=data,
                    meta=LLMCallMeta(
                        provider="fallback",
                        model="deterministic-v1",
                        latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                        fallback_reason="replay_cache_miss",
                        used_fallback=True,
                    ),
                )

        # mode == "live"
        last_error: str | None = None
        schema_failed = False
        attempts = 0
        for attempt in range(self.max_retries + 1):
            attempts += 1
            try:
                res = provider.generate_structured(
                    schema=schema,
                    prompt=prompt,
                    system_prompt=system_prompt,
                    timeout=timeout,
                )
                res.meta.attempts = attempts
                self.cache.put(
                    cache_key,
                    {
                        "data": res.data.model_dump(),
                        "meta": {
                            "provider": res.meta.provider,
                            "model": res.meta.model,
                            "tokens_in": res.meta.tokens_in,
                            "tokens_out": res.meta.tokens_out,
                            "latency_ms": res.meta.latency_ms,
                            "est_cost_usd": res.meta.est_cost_usd,
                            "fallback_reason": None,
                            "schema_failed": False,
                            "used_fallback": False,
                            "attempts": attempts,
                        },
                    },
                )
                return res
            except SchemaValidationFailure as exc:
                schema_failed = True
                last_error = f"{type(exc).__name__}: {exc}"
            except ValidationError as exc:
                schema_failed = True
                last_error = f"{type(exc).__name__}: {exc}"
            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
            if attempt < self.max_retries:
                time.sleep(0.25 * (2**attempt))

        # Escalate to Tier 3 Gemini only if enabled and configured
        if (
            not use_tier3
            and self.tier3 is not None
            and config.GEMINI_TIER3_ENABLED
            and config.GEMINI_API_KEY
        ):
            try:
                res = self.tier3.generate_structured(
                    schema=schema,
                    prompt=prompt,
                    system_prompt=system_prompt,
                    timeout=timeout,
                )
                res.meta.schema_failed = schema_failed
                return res
            except SchemaValidationFailure as exc:
                schema_failed = True
                last_error = f"{last_error}; tier3 {type(exc).__name__}: {exc}"
            except Exception as exc:
                last_error = f"{last_error}; tier3 {type(exc).__name__}: {exc}"

        t0 = time.perf_counter()
        data = fallback_fn()
        return LLMResult(
            data=data,
            meta=LLMCallMeta(
                provider="fallback",
                model="deterministic-v1",
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                fallback_reason=last_error or "provider_unavailable",
                schema_failed=schema_failed,
                used_fallback=True,
                attempts=attempts,
            ),
        )


def build_default_gateway(
    model: str | None = None,
    mode: str | None = None,
) -> LLMGateway:
    primary = OllamaProvider(model=model or config.OLLAMA_MODEL)
    tier3 = GeminiProvider() if config.GEMINI_API_KEY else None
    return LLMGateway(primary=primary, tier3=tier3, mode=mode or config.LLM_MODE)
