# Changelog

## 0.2.0 - 2026-12-29

- Layered architecture: pricing/tracker domain core, SQLite repository,
  service layer, CLI with subcommands (seed/add/list/summary/budgets/
  forecast/anomalies/import/export/prices/health).
- Monthly budgets: checks can be scoped to a month so budgets reset
  naturally; full budget status for every project, not only alerts.
- Linear month-end forecast and anomaly-day detection (>= 2x median day).
- Price tables loadable from JSON with validation; sample prices remain
  the labelled default. CSV import recomputes cost from the price table.
- Input validation (ISO dates/months, integer tokens), paginated and
  filtered record listing, env config, structured JSON logging, typed
  errors, Dockerfile + compose, expanded tests.

## 0.1.0

- Initial version: core implementation, demo, and unit tests.
