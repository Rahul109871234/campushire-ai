"""LLM & Embedding abstraction layer with offline deterministic semantic embeddings."""
from __future__ import annotations

import hashlib
import math
import re
from typing import List, Protocol

import numpy as np
import requests

from app.core.config import settings


class EmbeddingProvider(Protocol):
    name: str
    dim: int

    def embed(self, text: str) -> List[float]:
        ...


class LocalDeterministicEmbeddingProvider:
    """Offline dense vector encoder using signed feature hashing over word + char n-grams.

    Produces L2-normalized vectors of fixed dimension so cosine similarity works
    reliably without network access or external model downloads.
    """

    def __init__(self, dim: int = 384) -> None:
        self.name = "local_deterministic_ngram_hash"
        self.dim = dim

    def embed(self, text: str) -> List[float]:
        vec = np.zeros(self.dim, dtype=np.float32)
        cleaned = re.sub(r"[^a-z0-9+#.\s]", " ", text.lower())
        tokens = [t for t in cleaned.split() if len(t) >= 2]
        if not tokens:
            return vec.tolist()

        # Unigrams + bigrams + character 4-grams for technical tokens (e.g., pytorch, fastapi, c++)
        features: List[tuple[str, float]] = []
        for tok in tokens:
            features.append((f"w:{tok}", 1.5))
            if len(tok) >= 4:
                for i in range(len(tok) - 3):
                    features.append((f"c:{tok[i:i+4]}", 0.5))
        for i in range(len(tokens) - 1):
            features.append((f"b:{tokens[i]}_{tokens[i+1]}", 1.2))

        for feat, weight in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "little") % self.dim
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign * weight

        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec = vec / norm
        return [round(float(x), 6) for x in vec]


class OpenAIEmbeddingProvider:
    """Optional OpenAI embedding provider when explicitly configured."""

    def __init__(self, api_key: str, model: str = "text-embedding-3-small", dim: int = 384) -> None:
        self.name = f"openai:{model}"
        self.api_key = api_key
        self.model = model
        self.dim = dim
        self._fallback = LocalDeterministicEmbeddingProvider(dim=dim)

    def embed(self, text: str) -> List[float]:
        if not self.api_key:
            return self._fallback.embed(text)
        try:
            resp = requests.post(
                "https://api.openai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json={"model": self.model, "input": text[:8000], "dimensions": self.dim},
                timeout=12,
            )
            if resp.status_code == 200:
                return resp.json()["data"][0]["embedding"]
        except Exception:
            pass
        return self._fallback.embed(text)


class GeminiEmbeddingProvider:
    """Optional Google Gemini embedding provider using text-embedding-004."""

    def __init__(self, api_key: str, model: str = "text-embedding-004", dim: int = 384) -> None:
        self.name = f"gemini:{model}"
        self.api_key = api_key
        self.model = model
        self.dim = dim
        self._fallback = LocalDeterministicEmbeddingProvider(dim=dim)

    def embed(self, text: str) -> List[float]:
        if not self.api_key:
            return self._fallback.embed(text)
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:embedContent?key={self.api_key}"
            resp = requests.post(
                url,
                json={
                    "model": f"models/{self.model}",
                    "content": {"parts": [{"text": text[:8000]}]},
                    "outputDimensionality": self.dim,
                },
                timeout=12,
            )
            if resp.status_code == 200:
                values = resp.json().get("embedding", {}).get("values", [])
                if len(values) == self.dim:
                    return values
        except Exception:
            pass
        return self._fallback.embed(text)


class SarvamChatProvider:
    """Sarvam AI chat completions client (https://api.sarvam.ai/v1/chat/completions)."""

    def __init__(
        self,
        api_key: str,
        model: str = "sarvam-105b-conversations",
        api_url: str = "https://api.sarvam.ai/v1/chat/completions",
    ) -> None:
        self.name = f"sarvam:{model}"
        self.api_key = api_key
        self.model = model
        self.api_url = api_url

    def complete(self, system_prompt: str, user_prompt: str, max_tokens: int = 450, temperature: float = 0.4) -> str | None:
        if not self.api_key:
            return None
        try:
            is_reasoning = "conversations" not in self.model.lower() and self.model.lower().startswith("sarvam-105b")
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": temperature,
                "max_tokens": max(max_tokens, 1400) if is_reasoning else max_tokens,
            }
            if is_reasoning:
                payload["reasoning_effort"] = "low"
            resp = requests.post(
                self.api_url,
                headers={
                    "api-subscription-key": self.api_key,
                    "Content-Type": "application/json",
                    "X-Data-Retention": "none",
                    "X-No-Training": "true",
                },
                json=payload,
                timeout=35,
            )
            if resp.status_code == 200:
                choices = resp.json().get("choices", [])
                if choices:
                    return (choices[0].get("message", {}).get("content") or "").strip() or None
        except Exception:
            pass
        return None


class OpenAIChatProvider:
    """Optional OpenAI chat completions client."""

    def __init__(self, api_key: str, model: str = "gpt-4o-mini") -> None:
        self.name = f"openai:{model}"
        self.api_key = api_key
        self.model = model

    def complete(self, system_prompt: str, user_prompt: str, max_tokens: int = 450, temperature: float = 0.4) -> str | None:
        if not self.api_key:
            return None
        try:
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "X-No-Training": "true",
                },
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "store": False,
                },
                timeout=15,
            )
            if resp.status_code == 200:
                choices = resp.json().get("choices", [])
                if choices:
                    return (choices[0].get("message", {}).get("content") or "").strip() or None
        except Exception:
            pass
        return None


def get_llm_provider():
    if settings.llm_provider == "sarvam" or (settings.sarvam_api_key and settings.llm_provider == "local_deterministic"):
        if settings.sarvam_api_key:
            return SarvamChatProvider(
                api_key=settings.sarvam_api_key,
                model=settings.sarvam_model,
                api_url=settings.sarvam_api_url,
            )
    if settings.llm_provider == "openai" and settings.openai_api_key:
        return OpenAIChatProvider(api_key=settings.openai_api_key, model=settings.openai_model)
    return None


def get_embedding_provider() -> EmbeddingProvider:
    if settings.embedding_provider == "gemini" and settings.gemini_api_key:
        return GeminiEmbeddingProvider(
            api_key=settings.gemini_api_key,
            model=settings.gemini_embedding_model,
            dim=settings.embedding_dim,
        )
    if settings.embedding_provider == "openai" and settings.openai_api_key:
        return OpenAIEmbeddingProvider(
            api_key=settings.openai_api_key,
            model=settings.openai_embedding_model,
            dim=settings.embedding_dim,
        )
    return LocalDeterministicEmbeddingProvider(dim=settings.embedding_dim)


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0 or math.isnan(denom):
        return 0.0
    return float(np.clip(np.dot(a, b) / denom, -1.0, 1.0))
