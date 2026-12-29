# CLI notes

Global flags: `--db PATH`, `--prices FILE.json`, `--json`. Without
`--prices`, the labelled sample price table is used.

| Command | Effect |
| --- | --- |
| `demo` | Synthetic demo with aggregation, budget warning, forecast |
| `seed` | Store the synthetic demo rows and budgets (fresh database) |
| `add PROJECT MODEL IN OUT YYYY-MM-DD` | Record usage, cost computed |
| `list [--limit --offset --project --model --from --to]` | Paginated records |
| `summary [--month YYYY-MM]` | Totals by project/day/model/month, top projects, budgets |
| `set-budget PROJECT USD` | Monthly budget for a project |
| `budgets [--month YYYY-MM]` | Status for all projects plus active alerts |
| `forecast YYYY-MM [--as-of YYYY-MM-DD]` | Linear month-end projection |
| `anomalies [--multiplier 2.0]` | Days at least N x the median day |
| `import FILE.csv` | Import usage; cost recomputed from price table |
| `export [--format csv\|json] [--out FILE]` | Export records and totals |
| `prices` / `health` | Active price table with its label; counts |

Price table JSON: `{"model": {"input_usd_per_1k": 0.001,
"output_usd_per_1k": 0.002}}` or `{"model": [0.001, 0.002]}`.
