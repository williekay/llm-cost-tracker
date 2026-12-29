# LLM Cost Tracker

I built this because LLM spend hides in token counts until the invoice
lands. This tracker records usage per project, model, and day, prices it
from a table, aggregates it every way I actually look at it, warns before
a project blows its monthly budget, forecasts month-end spend, flags
anomaly days, and persists everything in SQLite with CSV/JSON
import/export.

The built-in price table holds sample prices I made up, dated 2026-12-29,
for models named `sample-mini`, `sample-standard`, and `sample-large`.
They are not any provider's real prices, and every summary labels them as
sample. Load your provider's current rates with `--prices prices.json`
before trusting a total for real money.

Python 3.11+, standard library only. No dependencies, no API keys, works
offline.

## Architecture

```mermaid
flowchart LR
    CLI[cli.py] --> Service[service.py]
    Service --> Tracker[tracker.py<br/>aggregation, budgets,<br/>forecast, anomalies]
    Tracker --> Pricing[pricing.py<br/>sample table / JSON file]
    Service --> Repo[(storage.py<br/>SQLite usage + budgets)]
    Config[config.py<br/>env settings] --> Service
```

Aggregation lives in the domain core; the service loads records from
SQLite and delegates, so in-memory and persistent totals can never
disagree. Budgets are monthly: a check scoped to a month only counts that
month, so January starts clean without a reset job. CSV import recomputes
cost from the price table instead of trusting a cost column in the file.
More in [docs/architecture.md](docs/architecture.md) and
[docs/api.md](docs/api.md).

## Quickstart

```bash
python scripts/demo.py
PYTHONPATH=src python -m llm_cost_tracker --db costs.db seed
PYTHONPATH=src python -m llm_cost_tracker --db costs.db summary --month 2026-12
PYTHONPATH=src python -m llm_cost_tracker --db costs.db budgets --month 2026-12
PYTHONPATH=src python -m llm_cost_tracker --db costs.db forecast 2026-12
PYTHONPATH=src python -m llm_cost_tracker --db costs.db add support-bot sample-mini 1000 500 2026-12-30
make test
docker compose run --rm llm-cost-tracker   # demo in a container
```

Configuration is environment-only (see `.env.example`): database path,
optional price-table file, budget warning threshold, log level.

## CLI usage, real output

After seeding the synthetic demo data:

```json
$ llm-cost-tracker --db costs.db budgets --month 2026-12
{"month": "2026-12",
 "status": [
   {"project": "doc-search", "spent_usd": 1.467, "budget_usd": 5.0,
    "pct_used": 0.2934, "level": "ok", "month": "2026-12"},
   {"project": "support-bot", "spent_usd": 0.3945, "budget_usd": 0.45,
    "pct_used": 0.8767, "level": "warning", "month": "2026-12"}],
 "alerts": [{"project": "support-bot", "level": "warning", ...}]}

$ llm-cost-tracker --db costs.db forecast 2026-12
{"month": "2026-12", "spent_usd": 1.8615, "elapsed_days": 29,
 "days_in_month": 31, "daily_average_usd": 0.06419,
 "projected_month_usd": 1.989879,
 "method": "average daily spend projected linearly"}
```

## Demo results, measured

`python scripts/demo.py` with the sample prices and synthetic usage rows
I wrote for the demo, re-run 2026-12-29:

```
Records: 7  Total cost: $1.8615
By project: {'doc-search': '$1.4670', 'support-bot': '$0.3945'}
By day:     {'2026-12-27': '$0.4980', '2026-12-28': '$0.9525', '2026-12-29': '$0.4110'}
By model:   {'sample-large': '$0.6600', 'sample-mini': '$0.1605', 'sample-standard': '$1.0410'}
By month:   {'2026-12': '$1.8615'}
BUDGET WARNING: support-bot spent $0.3945 of $0.45 (87.7%) in 2026-12
Forecast 2026-12: spent $1.8615 over 29 elapsed days, projected month-end $1.9899 (average daily spend projected linearly)
Anomaly days (>=2x median): []
```

The demo rows are not real traffic and the prices are invented. The point
they prove: aggregation adds up across every cut (project, day, model,
month all reconcile to $1.8615), the budget warning fires at 87.7%
before the budget is exceeded, and the same totals survive a round-trip
through SQLite and CSV export/import, which the tests assert.

## Tests

30 tests, standard library `unittest`, all offline:

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

They cover cost math, unknown-model and negative-token errors, record
validation, price-table loading from dict and file, aggregation by
project/day/model/month, monthly budget reset behaviour, warning and
exceeded levels, forecast math, anomaly detection, CSV import with a
deliberately wrong cost column, export round-trips, persistence across a
database reopen, filtered/paginated listing, config validation, and CLI
round-trips. CI runs them on Python 3.11 and 3.12, runs the demo, and
greps for common credential shapes.

## Design decisions and tradeoffs

- **One aggregation implementation.** SQL stores rows; Python computes
  totals. Simpler to verify, and fine until row counts get large, at
  which point the repository boundary is where SQL aggregation belongs.
- **Monthly budgets with explicit month scoping.** No reset job, no
  ambiguity about which spend counts.
- **Linear forecast, labelled as such.** Average daily spend projected to
  month-end. It will be wrong when usage is bursty; it is still the
  number I want next to a budget warning, and the method ships in the
  output.
- **Import recomputes cost.** Files lie, get edited, and go stale against
  price changes. The price table is the source of truth.

## Honest limitations

- No provider integration. Something else has to feed it token counts;
  there is no API polling or billing reconciliation.
- Prices are static per table load: no historical price versioning, so
  repricing a model reprices old records on re-import, no currency
  conversion, no tax.
- The forecast is a straight line. Weekday/weekend patterns and growth
  trends are not modelled.
- Anomaly detection is a median multiple with a 3-day minimum. It catches
  spikes, not slow leaks.

## Roadmap

- Historical price versions with effective dates, so totals stay stable
  when a provider changes rates.
- Per-project daily budget caps in addition to monthly.
- A small HTML summary export for sharing spend with non-technical
  stakeholders.

## License

MIT. See [LICENSE](LICENSE).

Docker build and run verified Dec 29, 2026: image `williekay/llm-cost-tracker:local` built from this Dockerfile and the container default demo command exited 0.
