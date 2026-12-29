"""Service layer: persistent tracker over SQLite.

The in-memory CostTracker stays the domain core for aggregation, budgets,
forecast, and anomaly detection; the service loads records/budgets from
SQLite, delegates, and writes new records back. At portfolio scale that is
simpler and easier to verify than duplicating aggregation in SQL.
"""
from __future__ import annotations

from .config import Settings
from .logging_setup import get_logger, log_event
from .pricing import PRICE_TABLE, SAMPLE_PRICES_AS_OF, load_price_table
from .storage import UsageRepository
from .tracker import CostTracker

# Synthetic demo usage I wrote for the demo; not real traffic.
DEMO_ROWS = [
    ("support-bot", "sample-mini", 42000, 18000, "2026-12-27"),
    ("support-bot", "sample-mini", 51000, 22000, "2026-12-28"),
    ("support-bot", "sample-standard", 30000, 12000, "2026-12-28"),
    ("support-bot", "sample-mini", 48000, 20000, "2026-12-29"),
    ("doc-search", "sample-standard", 90000, 15000, "2026-12-27"),
    ("doc-search", "sample-large", 20000, 6000, "2026-12-28"),
    ("doc-search", "sample-standard", 75000, 11000, "2026-12-29"),
]
DEMO_BUDGETS = {"support-bot": 0.45, "doc-search": 5.00}


class TrackerService:
    def __init__(self, settings=None, repository=None, price_table=None):
        self.settings = settings or Settings()
        self.repository = repository or UsageRepository(self.settings.database_path)
        if price_table is not None:
            self.price_table = price_table
            self.prices_label = "custom price table"
        elif self.settings.prices_path:
            self.price_table = load_price_table(self.settings.prices_path)
            self.prices_label = f"price table from {self.settings.prices_path}"
        else:
            self.price_table = PRICE_TABLE
            self.prices_label = SAMPLE_PRICES_AS_OF
        self.logger = get_logger(level=self.settings.log_level)

    def _tracker(self):
        tracker = CostTracker(price_table=self.price_table)
        tracker.records = self.repository.all_records()
        tracker.budgets = self.repository.budgets()
        return tracker

    def record(self, project, model, input_tokens, output_tokens, day):
        tracker = CostTracker(price_table=self.price_table)
        record = tracker.record(project, model, input_tokens, output_tokens, day)
        record_id = self.repository.add_record(record)
        log_event(self.logger, "info", "usage recorded", project=project,
                  model=model, day=record.day, cost=record.cost)
        return record_id, record

    def set_budget(self, project, monthly_budget_usd):
        tracker = CostTracker(price_table=self.price_table)
        tracker.set_budget(project, monthly_budget_usd)  # validation
        self.repository.set_budget(project.strip(), float(monthly_budget_usd))
        return {"project": project.strip(),
                "monthly_budget_usd": float(monthly_budget_usd)}

    def summary(self, month=None):
        data = self._tracker().summary(month=month)
        data["prices"] = self.prices_label
        return data

    def budgets(self, month=None):
        tracker = self._tracker()
        return {
            "month": month,
            "status": tracker.budget_status(
                month=month, warn_at=self.settings.budget_warn_at),
            "alerts": [a.to_dict() for a in tracker.check_budgets(
                warn_at=self.settings.budget_warn_at, month=month)],
        }

    def forecast(self, month, as_of_day=None):
        return self._tracker().forecast_month(month, as_of_day)

    def anomalies(self, multiplier=2.0):
        return {"multiplier": multiplier,
                "anomaly_days": self._tracker().anomaly_days(multiplier)}

    def import_csv(self, text):
        tracker = CostTracker(price_table=self.price_table)
        imported = tracker.import_csv(text)
        for record in tracker.records:
            self.repository.add_record(record)
        return imported

    def export_csv(self):
        return self._tracker().export_csv()

    def export_json(self):
        return self._tracker().export_json()

    def prices(self):
        return {"label": self.prices_label,
                "models": [p.to_dict() for p in
                           sorted(self.price_table.values(),
                                  key=lambda p: p.model)]}

    def seed_demo(self):
        """Synthetic demo rows and budgets, clearly labelled. Idempotent
        only in the sense that it refuses to double-seed an empty check:
        callers should seed a fresh database."""
        if self.repository.counts()["records"]:
            return {"seeded": 0, "note": "database already has records"}
        for row in DEMO_ROWS:
            self.record(*row)
        for project, budget in DEMO_BUDGETS.items():
            self.set_budget(project, budget)
        return {"seeded": len(DEMO_ROWS), "budgets": DEMO_BUDGETS,
                "note": "synthetic demo usage, sample prices"}

    def health(self):
        return {"status": "ok", "prices": self.prices_label,
                **self.repository.counts()}
