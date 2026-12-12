"""Responses fixtures and opt-in benchmark metering, without provider logs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from openai import APIError, AuthenticationError, PermissionDeniedError, RateLimitError

from campaignlens.llm_client import F4_SYSTEM_PROMPT, MAX_OUTPUT_TOKENS, SQLGenerationResult

PRICE = {
    "model": "gpt-6.2-sol",
    "service_tier": "default",
    "verified_on": "2026-12-11",
    "source": "https://developers.openai.com/api/docs/models/gpt-6.2-sol",
    "cache_source": "https://developers.openai.com/api/docs/guides/prompt-caching",
    "usd_per_million_tokens": {
        "input": "2.00", "cached_input": "0.10", "cache_write_30m": "2.50",
        "cache_write_12h": "5.00", "output": "10.00",
    },
}
_RATES = {name: Decimal(rate) for name, rate in PRICE["usd_per_million_tokens"].items()}
_MILLION = Decimal(1_000_000)


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int
    cached_input_tokens: int | None
    cache_write_tokens: int | None
    write_30m_tokens: int | None
    write_12h_tokens: int | None


def _token_count(obj: object, key: str) -> int | None:
    value = getattr(obj, key, None)
    return value if type(value) is int and value >= 0 else None


def _read_usage(response: object) -> Usage | None:
    usage = getattr(response, "usage", None)
    input_count = _token_count(usage, "input_tokens")
    output_count = _token_count(usage, "output_tokens")
    if input_count is None or output_count is None:
        return None
    detail = getattr(usage, "input_tokens_details", None)
    write = getattr(detail, "cache_write_tokens_details", None)
    return Usage(
        input_count, output_count, _token_count(detail, "cached_tokens"),
        _token_count(detail, "cache_write_tokens"),
        _token_count(write, "ttl_30m_tokens"), _token_count(write, "ttl_12h_tokens"),
    )


def _has_verified_price(model: str | None) -> bool:
    if model == PRICE["model"]:
        return True
    prefix = f"{PRICE['model']}-"
    if model and model.startswith(prefix):
        try:
            return date.fromisoformat(model[len(prefix):]).isoformat() == model[len(prefix):]
        except ValueError:
            return False
    return False


def estimated_cost(usage: Usage | None, model: str | None, tier: str | None) -> Decimal | None:
    if usage is None or not _has_verified_price(model) or tier != PRICE["service_tier"]:
        return None
    cached, written = usage.cached_input_tokens, usage.cache_write_tokens
    if cached is None or written is None or cached + written > usage.input_tokens:
        return None
    if written:
        short, long = usage.write_30m_tokens, usage.write_12h_tokens
        if short is None or long is None or short + long != written:
            return None
    else:
        short, long = 0, 0
    ordinary = usage.input_tokens - cached - written
    input_multiplier, output_multiplier = (2, Decimal("1.5")) if usage.input_tokens > 272_000 else (1, Decimal(1))
    return (
        input_multiplier * (
            ordinary * _RATES["input"] + cached * _RATES["cached_input"]
            + short * _RATES["cache_write_30m"] + long * _RATES["cache_write_12h"]
        ) + output_multiplier * usage.output_tokens * _RATES["output"]
    ) / _MILLION


def reserve_for(question: str) -> Decimal:
    prompt = {"instructions": F4_SYSTEM_PROMPT, "input": question, "schema": SQLGenerationResult.model_json_schema()}
    input_estimate = len(json.dumps(prompt, ensure_ascii=False).encode("utf-8")) + 1024
    # Treat every estimated input token as a 12-hour cache write for the spending estimate.
    return (input_estimate * _RATES["cache_write_12h"] + MAX_OUTPUT_TOKENS * _RATES["output"]) / _MILLION


class RecordedResponses:
    """Meter one case using the existing Responses interface."""

    def __init__(self, responses, *, live: bool = False):
        self._responses = responses
        self._live = live
        self.calls = 0
        self.usage = None
        self.model = None
        self.tier = None
        self.stop_reason = None

    def create(self, **kwargs):
        if self.calls or kwargs["store"] is not False:
            raise RuntimeError("Cada caso requiere una única petición con store=False.")
        kwargs["instructions"] = F4_SYSTEM_PROMPT
        if self._live:
            kwargs["service_tier"] = PRICE["service_tier"]
        self.calls += 1
        try:
            response = self._responses.create(**kwargs)
        except RateLimitError:
            self.stop_reason = "quota_or_rate_limit"
            raise
        except (AuthenticationError, PermissionDeniedError):
            self.stop_reason = "provider_access"
            raise
        except (APIError, json.JSONDecodeError):
            self.stop_reason = "provider_error"
            raise
        provider_error = getattr(response, "error", None)
        if getattr(provider_error, "code", None) in {"rate_limit_exceeded", "insufficient_quota"}:
            self.stop_reason = "quota_or_rate_limit"
        elif provider_error is not None or getattr(response, "status", None) == "failed":
            self.stop_reason = "provider_error"
        self.usage = _read_usage(response)
        self.model = getattr(response, "model", None)
        self.tier = getattr(response, "service_tier", None)
        return response


class FixtureResponses:
    """Local responses based on authored SQL, independent of the Pandas oracle."""

    def __init__(self, fixtures: dict[str, str | None]):
        self._fixtures = fixtures

    def create(self, **kwargs) -> SimpleNamespace:
        sql = self._fixtures[kwargs["input"][0]["content"]]
        payload = (
            {"status": "sql", "sql": sql, "reason": None} if sql is not None
            else {"status": "out_of_scope", "sql": None, "reason": "Caso fuera de alcance simulado."}
        )
        return SimpleNamespace(
            status="completed",
            output=[SimpleNamespace(
                type="message", status="completed",
                content=[SimpleNamespace(type="output_text", text=json.dumps(payload))],
            )],
        )
