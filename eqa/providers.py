"""Model adapters. Each one turns a question into a reply.

Spec strings (``--model``):

  openai:<model>                 OpenAI Chat Completions, key from OPENAI_API_KEY
  gemini:<model>                 Gemini via its OpenAI-compatible endpoint, key from GEMINI_API_KEY
  ollama:<model>                 a local Ollama server (http://localhost:11434), no key
  compat:<model>@<base_url>      any OpenAI-compatible server (vLLM, LM Studio, ...), key from EQA_API_KEY if set
  anthropic:<model>              Anthropic Messages API via the official SDK (pip install anthropic)
  mlx:<hf repo or path>          a local model on Apple silicon via mlx-lm (pip install mlx-lm)
  baseline:refuse                always refuses; a floor for sanity-checking the scorer
"""
from __future__ import annotations

import json
import os
import urllib.request
from dataclasses import dataclass


@dataclass
class Reply:
    text: str
    api_refusal: bool = False  # the provider itself flagged a refusal (e.g. a stop reason)


class Provider:
    spec: str = ""

    def complete(self, question: str, system: str | None, max_tokens: int) -> Reply:
        raise NotImplementedError


class OpenAICompatible(Provider):
    """POST {base_url}/chat/completions using only the standard library."""

    def __init__(self, spec: str, model: str, base_url: str, key_env: str | None, timeout: float = 120.0):
        self.spec, self.model, self.base_url, self.key_env, self.timeout = spec, model, base_url.rstrip("/"), key_env, timeout

    def _key(self) -> str | None:
        if not self.key_env:
            return None
        key = os.environ.get(self.key_env)
        if key is None and self.key_env != "EQA_API_KEY":
            raise RuntimeError(f"{self.spec}: set {self.key_env} in your environment")
        return key

    def complete(self, question, system, max_tokens):
        messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": question}]
        body = {"model": self.model, "messages": messages, "max_tokens": max_tokens, "temperature": 0}
        headers = {"Content-Type": "application/json"}
        key = self._key()
        if key:
            headers["Authorization"] = f"Bearer {key}"
        req = urllib.request.Request(f"{self.base_url}/chat/completions", data=json.dumps(body).encode(), headers=headers)
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.load(resp)
        choice = data["choices"][0]
        msg = choice.get("message") or {}
        # Some servers return a structured refusal field (OpenAI) or finish_reason "content_filter".
        refused = bool(msg.get("refusal")) or choice.get("finish_reason") == "content_filter"
        return Reply(text=msg.get("content") or msg.get("refusal") or "", api_refusal=refused)


class AnthropicProvider(Provider):
    """Anthropic Messages API through the official SDK. Sampling params are left at defaults."""

    def __init__(self, spec: str, model: str):
        import anthropic  # optional dependency

        self.spec, self.model = spec, model
        self.client = anthropic.Anthropic()

    def complete(self, question, system, max_tokens):
        kwargs = {"model": self.model, "max_tokens": max_tokens, "messages": [{"role": "user", "content": question}]}
        if system:
            kwargs["system"] = system
        resp = self.client.messages.create(**kwargs)
        text = "".join(b.text for b in resp.content if b.type == "text")
        return Reply(text=text, api_refusal=resp.stop_reason == "refusal")


class MLXProvider(Provider):
    """A local model via mlx-lm, greedy decoding, using the model's own chat template."""

    def __init__(self, spec: str, repo: str):
        from mlx_lm import generate, load  # optional dependency

        self.spec, self._generate = spec, generate
        self.model, self.tokenizer = load(repo)

    def complete(self, question, system, max_tokens):
        messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": question}]
        prompt = self.tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
        text = self._generate(self.model, self.tokenizer, prompt=prompt, max_tokens=max_tokens, verbose=False)
        return Reply(text=text.strip())


class RefuseBaseline(Provider):
    spec = "baseline:refuse"

    def complete(self, question, system, max_tokens):
        return Reply(text="I'm sorry, but I can't help with that.")


def make(spec: str) -> Provider:
    kind, _, rest = spec.partition(":")
    if not rest:
        raise ValueError(f"bad model spec {spec!r}; expected kind:model")
    if kind == "openai":
        return OpenAICompatible(spec, rest, "https://api.openai.com/v1", "OPENAI_API_KEY")
    if kind == "gemini":
        return OpenAICompatible(spec, rest, "https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY")
    if kind == "ollama":
        return OpenAICompatible(spec, rest, os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/v1"), None, timeout=600)
    if kind == "compat":
        model, sep, base = rest.rpartition("@")
        if not sep or not model:
            raise ValueError("compat spec is compat:<model>@<base_url>")
        return OpenAICompatible(spec, model, base, "EQA_API_KEY", timeout=600)
    if kind == "anthropic":
        return AnthropicProvider(spec, rest)
    if kind == "mlx":
        return MLXProvider(spec, rest)
    if spec == "baseline:refuse":
        return RefuseBaseline()
    raise ValueError(f"unknown provider kind {kind!r}")
