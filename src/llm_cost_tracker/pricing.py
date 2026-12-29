"""Sample price table.

These are SAMPLE prices I made up for the demo, dated 2026-12-29. They are not
any provider's real prices. Swap in your provider's current rates before using
this for real money decisions.
"""
from dataclasses import dataclass

SAMPLE_PRICES_AS_OF = "2026-12-29 (sample prices, not a provider quote)"

@dataclass(frozen=True)
class ModelPrice:
    model: str
    input_usd_per_1k: float
    output_usd_per_1k: float

PRICE_TABLE = {
    "sample-mini": ModelPrice("sample-mini", 0.0005, 0.0015),
    "sample-standard": ModelPrice("sample-standard", 0.003, 0.012),
    "sample-large": ModelPrice("sample-large", 0.015, 0.060),
}

def cost_usd(model, input_tokens, output_tokens, table=None):
    table = table or PRICE_TABLE
    if model not in table:
        raise KeyError(f"no price for model {model!r}; known: {sorted(table)}")
    if input_tokens < 0 or output_tokens < 0:
        raise ValueError("token counts cannot be negative")
    p = table[model]
    return (input_tokens / 1000.0) * p.input_usd_per_1k + \
           (output_tokens / 1000.0) * p.output_usd_per_1k
