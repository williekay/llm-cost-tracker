# LLM Cost Tracker

I built this because LLM spend hides in token counts until the invoice lands.
This tracker records usage per project, model, and day, prices it from a
table, aggregates it, warns before a project blows its budget, and exports to
CSV or JSON.

The price table holds sample prices I made up, dated 2026-12-29, for models
named `sample-mini`, `sample-standard`, and `sample-large`. They are not any
provider's real prices. Swap in current provider rates before trusting a total.

## Architecture

- `src/llm_cost_tracker/pricing.py`: the labelled sample price table and the
  cost calculation (input and output tokens priced separately per 1k).
- `src/llm_cost_tracker/tracker.py`: `CostTracker` with usage records,
  aggregation by project/day/model, token totals, budget alerts (warning at
  80 percent, exceeded at 100 percent), and CSV/JSON export.
- `scripts/demo.py`: 7 usage records across 3 days and 2 projects.

## Quickstart

```bash
python scripts/demo.py
PYTHONPATH=src python -m unittest discover -s tests -v
```

Python 3.11+, standard library only. No dependencies, no API keys, works offline.

## Demo results (measured)

`python scripts/demo.py` with the sample prices:

```
Records: 7  Total cost: $1.8615
By project: {'doc-search': '$1.4670', 'support-bot': '$0.3945'}
By day:     {'2026-12-27': '$0.4980', '2026-12-28': '$0.9525', '2026-12-29': '$0.4110'}
BUDGET WARNING: support-bot spent $0.3945 of $0.45 (87.7%)
```

The demo usage rows are numbers I wrote for the demo, not real traffic. The
point they prove: aggregation adds up across every cut, and the budget warning
fires at 87.7 percent, before the budget is actually exceeded.

9 unit tests, all passing.

## Limitations

- In-memory only. Records vanish on restart; there is no database or file
  persistence beyond the exports.
- Budgets are per project with no time window; a monthly budget does not reset
  itself.
- No provider integration. Something else has to feed it token counts.
- Prices are static sample values with no currency conversion or tax.

## License

MIT. See [LICENSE](LICENSE).
