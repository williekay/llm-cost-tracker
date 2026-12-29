"""Sample price table and cost calculation.

These are SAMPLE prices I made up for the demo, dated 2026-12-29, for
models named sample-mini / sample-standard / sample-large. They are not
any provider's real prices. Load your provider's current rates from a
JSON file (see load_price_table) before trusting a total for real money.
"""
from __future__ import annotations

import json
import pathlib
from dataclasses import dataclass

from .errors import UnknownModelError, ValidationError

SAMPLE_PRICES_AS_OF = "2026-12-29 (sample prices, not a provider quote)"


@dataclass(frozen=True)
class ModelPrice:
    model: str
    input_usd_per_1k: float
    output_usd_per_1k: float

    def __post_init__(self):
        if not self.model or not str(self.model).strip():
            raise ValidationError("model name must be non-empty")
        if self.input_usd_per_1k < 0 or self.output_usd_per_1k < 0:
            raise ValidationError(f"prices for {self.model} cannot be negative")

    def to_dict(self):
        return {"model": self.model,
                "input_usd_per_1k": self.input_usd_per_1k,
                "output_usd_per_1k": self.output_usd_per_1k}


PRICE_TABLE = {
    "sample-mini": ModelPrice("sample-mini", 0.0005, 0.0015),
    "sample-standard": ModelPrice("sample-standard", 0.003, 0.012),
    "sample-large": ModelPrice("sample-large", 0.015, 0.060),
}


def price_table_from_dict(data):
    """Build a price table from {model: {input_usd_per_1k, output_usd_per_1k}}
    or {model: [input, output]}. Validates every entry."""
    if not isinstance(data, dict) or not data:
        raise ValidationError("price table must be a non-empty JSON object")
    table = {}
    for model, spec in data.items():
        try:
            if isinstance(spec, dict):
                table[model] = ModelPrice(
                    model, float(spec["input_usd_per_1k"]),
                    float(spec["output_usd_per_1k"]))
            else:
                table[model] = ModelPrice(model, float(spec[0]), float(spec[1]))
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ValidationError(f"invalid price entry for {model!r}: {exc}") from exc
    return table


def load_price_table(path):
    path = pathlib.Path(path)
    if not path.exists():
        raise ValidationError(f"price table file not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValidationError(f"{path}: invalid JSON: {exc}") from exc
    return price_table_from_dict(data)


def cost_usd(model, input_tokens, output_tokens, table=None):
    table = table or PRICE_TABLE
    if model not in table:
        raise UnknownModelError(
            f"no price for model {model!r}; known: {sorted(table)}")
    for label, value in (("input_tokens", input_tokens),
                         ("output_tokens", output_tokens)):
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise ValidationError(f"{label} must be a number")
        if value < 0:
            raise ValidationError("token counts cannot be negative")
    price = table[model]
    return (input_tokens / 1000.0) * price.input_usd_per_1k + \
        (output_tokens / 1000.0) * price.output_usd_per_1k
