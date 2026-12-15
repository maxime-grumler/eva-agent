"""Claude API access and cost accounting.

One place for the model choice, the request defaults and the token prices, so every run
(extraction, agent, RAG baseline) is measured the same way.
"""

import json
import os
from dataclasses import dataclass, field
from typing import Any

from dotenv import load_dotenv

load_dotenv()

DEFAULT_MODEL = "claude-opus-5-5"
DEFAULT_EFFORT = "high"
FALLBACK_BETA = "server-side-fallback-2026-07-01"

# USD per million tokens: input, output, cache read, cache write (5 min).
# Anthropic list prices; check https://platform.claude.com/docs/en/about-claude/pricing.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00, 0.20, 5.00),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
}


def model() -> str:
    return os.environ.get("EVA_MODEL", DEFAULT_MODEL)


def effort() -> str:
    return os.environ.get("EVA_EFFORT", DEFAULT_EFFORT)


class RefusalError(RuntimeError):
    pass


@dataclass
class Usage:
    """Token counts summed over all calls of one run."""

    model: str
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    served_by: set[str] = field(default_factory=set)

    def add(self, response: Any) -> None:
        u = response.usage
        self.calls += 1
        self.input_tokens += u.input_tokens or 0
        self.output_tokens += u.output_tokens or 0
        self.cache_read_tokens += getattr(u, "cache_read_input_tokens", 0) or 0
        self.cache_write_tokens += getattr(u, "cache_creation_input_tokens", 0) or 0
        self.served_by.add(getattr(response, "model", self.model))

    @property
    def cost_usd(self) -> float:
        p_in, p_out, p_read, p_write = PRICES.get(self.model, PRICES[DEFAULT_MODEL])
        return (
            self.input_tokens * p_in
            + self.output_tokens * p_out
            + self.cache_read_tokens * p_read
            + self.cache_write_tokens * p_write
        ) / 1_000_000

    def to_dict(self) -> dict:
        return {
            "model": self.model,
            "served_by": sorted(self.served_by),
            "calls": self.calls,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cache_read_tokens": self.cache_read_tokens,
            "cache_write_tokens": self.cache_write_tokens,
            "cost_usd": round(self.cost_usd, 4),
        }


def make_client():
    """The default client resolves ANTHROPIC_API_KEY (also from .env) or an `ant auth login` profile."""
    import anthropic

    return anthropic.Anthropic()


def create(client, usage: Usage, **kwargs):
    """One Messages API call with the project defaults: adaptive thinking (always on for
    Claude Opus 5.5), explicit effort, and server-side fallback on refusals."""
    output_config = {"effort": effort(), **kwargs.pop("output_config", {})}
    response = client.beta.messages.create(
        model=usage.model,
        betas=[FALLBACK_BETA],
        fallbacks="default",
        output_config=output_config,
        **kwargs,
    )
    usage.add(response)
    if response.stop_reason == "refusal":
        raise RefusalError("the model declined the request, also after fallback")
    return response


def response_text(response) -> str:
    return "".join(b.text for b in response.content if b.type == "text")


def response_json(response) -> dict:
    """With output_config.format the text block is valid JSON matching the schema."""
    return json.loads(response_text(response))
