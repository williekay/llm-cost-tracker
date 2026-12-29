# Architecture

| Layer | Module | Responsibility |
| --- | --- | --- |
| Domain | `pricing.py` | Sample price table, JSON price-table loading, cost math |
| Domain | `tracker.py` | Records, aggregation, monthly budgets, forecast, anomalies, import/export |
| Storage | `storage.py` | SQLite usage records and budgets, filtered/paginated listing |
| Service | `service.py` | Persistent tracker, synthetic seed data, price labelling |
| Interface | `cli.py` | Subcommands |
| Cross-cutting | `config.py`, `errors.py`, `logging_setup.py` | Env config, typed errors, JSON logs |

## Decisions worth naming

- **Aggregation lives in the domain core, not SQL.** The service loads
  records from SQLite and delegates to `CostTracker`. At this scale that
  keeps one implementation of every total, so the in-memory and persistent
  paths can never disagree. It would stop being the right call at millions
  of rows; the repository boundary is where SQL aggregation would go.
- **Budgets are monthly and month-scoped checks are explicit.**
  `check_budgets(month="2026-12")` counts only that month, so January
  starts clean without a reset job. `month=None` checks all recorded
  spend, which is what the original version did.
- **CSV import recomputes cost.** A `cost_usd` column in an imported file
  is ignored; totals always come from the current price table. There is a
  test with a deliberately wrong 999.0 cost in the file.
- **Sample prices are labelled everywhere.** Summaries and health output
  carry the price label, so a screenshot of a total cannot quietly pass
  sample prices off as a provider quote.
