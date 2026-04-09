"""LLM backbone — modern OpenAI Chat Completions API with cost tracking and retries.

Replaces the deprecated text-davinci-003 Completion API with GPT-4o/GPT-4-turbo
Chat Completions. Includes token counting, cost estimation, and automatic retries.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

import tiktoken
from openai import OpenAI, APIError, RateLimitError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from actgpt.core.config import AIModel, Settings

logger = logging.getLogger(__name__)

# Approximate cost per 1K tokens (input/output) as of 2024
MODEL_COSTS: dict[str, tuple[float, float]] = {
    "gpt-4o": (0.005, 0.015),
    "gpt-4o-mini": (0.00015, 0.0006),
    "gpt-4-turbo": (0.01, 0.03),
    "gpt-4": (0.03, 0.06),
    "gpt-3.5-turbo": (0.0005, 0.0015),
}


@dataclass
class UsageStats:
    """Track API usage across a session."""

    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_requests: int = 0
    total_cost_usd: float = 0.0
    request_history: list[dict] = field(default_factory=list)

    def record(self, model: str, prompt_tokens: int, completion_tokens: int) -> float:
        """Record a request and return its estimated cost."""
        self.total_prompt_tokens += prompt_tokens
        self.total_completion_tokens += completion_tokens
        self.total_requests += 1

        input_cost, output_cost = MODEL_COSTS.get(model, (0.01, 0.03))
        cost = (prompt_tokens / 1000 * input_cost) + (completion_tokens / 1000 * output_cost)
        self.total_cost_usd += cost

        self.request_history.append(
            {
                "model": model,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "cost_usd": round(cost, 6),
            }
        )
        return cost

    def summary(self) -> str:
        """Human-readable usage summary."""
        return (
            f"Requests: {self.total_requests} | "
            f"Tokens: {self.total_prompt_tokens + self.total_completion_tokens} "
            f"({self.total_prompt_tokens} in / {self.total_completion_tokens} out) | "
            f"Cost: ${self.total_cost_usd:.4f}"
        )


class LLMBackbone:
    """Modern OpenAI Chat Completions wrapper with retries and cost tracking.

    Uses the new openai>=1.0 client with chat completions endpoint,
    replacing the deprecated Completion.create API.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.usage = UsageStats()

        client_kwargs: dict = {"api_key": settings.openai_api_key}
        if settings.openai_base_url:
            client_kwargs["base_url"] = settings.openai_base_url

        self.client = OpenAI(**client_kwargs)
        self._encoder: Optional[tiktoken.Encoding] = None

    def _get_encoder(self) -> tiktoken.Encoding:
        """Lazy-load the tiktoken encoder."""
        if self._encoder is None:
            try:
                self._encoder = tiktoken.encoding_for_model(self.settings.model.value)
            except KeyError:
                self._encoder = tiktoken.get_encoding("cl100k_base")
        return self._encoder

    def count_tokens(self, text: str) -> int:
        """Count tokens in a string."""
        return len(self._get_encoder().encode(text))

    @retry(
        retry=retry_if_exception_type(RateLimitError),
        wait=wait_exponential(multiplier=1, min=2, max=60),
        stop=stop_after_attempt(5),
        reraise=True,
    )
    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """Generate a response using Chat Completions API.

        Args:
            prompt: The user message / instruction.
            system_prompt: Optional system message for context.
            model: Override the default model.
            temperature: Override the default temperature.
            max_tokens: Override the default max_tokens.

        Returns:
            Generated text response.

        Raises:
            RuntimeError: If cost limit is exceeded.
            APIError: If the API call fails after retries.
        """
        model = model or self.settings.model.value
        temperature = temperature if temperature is not None else self.settings.temperature
        max_tokens = max_tokens or self.settings.max_tokens

        # Cost limit check
        if self.usage.total_cost_usd >= self.settings.cost_limit_usd:
            raise RuntimeError(
                f"Cost limit exceeded: ${self.usage.total_cost_usd:.4f} >= "
                f"${self.settings.cost_limit_usd:.2f}. Increase cost_limit_usd to continue."
            )

        messages: list[dict] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        logger.debug(f"LLM request: model={model}, temp={temperature}, max_tokens={max_tokens}")

        response = self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=1,
            frequency_penalty=0,
            presence_penalty=0,
        )

        text = response.choices[0].message.content or ""

        # Record usage
        usage = response.usage
        if usage:
            cost = self.usage.record(
                model=model,
                prompt_tokens=usage.prompt_tokens,
                completion_tokens=usage.completion_tokens,
            )
            logger.debug(f"Request cost: ${cost:.6f} | {self.usage.summary()}")

        return text

    def generate_code(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Generate Python code — uses temperature=0 for deterministic output.

        Strips markdown code fences if present.
        """
        text = self.generate(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=0.0,
        )

        # Strip markdown code fences
        text = text.strip()
        if text.startswith("```python"):
            text = text[len("```python") :]
        elif text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]

        return text.strip()
