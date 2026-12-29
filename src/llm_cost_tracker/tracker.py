"""Usage records, aggregation, budgets, forecast, export (domain core).

Budgets are monthly by default: check_budgets(month="2026-12") only counts
that month's spend, so a monthly budget effectively resets each month.
Pass month=None to check against all recorded spend.
"""
from __future__ import annotations

import calendar
import csv
import datetime
import io
import json
import statistics
from collections import defaultdict
from dataclasses import asdict, dataclass

from .errors import ValidationError
from .pricing import cost_usd


def validate_day(day):
    try:
        parsed = datetime.date.fromisoformat(str(day))
    except ValueError as exc:
        raise ValidationError(f"day must be an ISO date (YYYY-MM-DD), got {day!r}") from exc
    return parsed.isoformat()


def validate_month(month):
    try:
        year, mon = str(month).split("-")
        datetime.date(int(year), int(mon), 1)
    except (ValueError, TypeError) as exc:
        raise ValidationError(f"month must be YYYY-MM, got {month!r}") from exc
    return f"{int(year):04d}-{int(mon):02d}"


@dataclass(frozen=True)
class UsageRecord:
    project: str
    model: str
    input_tokens: int
    output_tokens: int
    day: str            # ISO date, e.g. 2026-12-29
    cost: float = 0.0   # filled by the tracker when recorded

    @property
    def month(self):
        return self.day[:7]

    @property
    def total_tokens(self):
        return self.input_tokens + self.output_tokens

    def to_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class BudgetAlert:
    project: str
    spent_usd: float
    budget_usd: float
    pct_used: float
    level: str          # warning (>= warn_at) | exceeded (>=100%)
    month: str | None = None

    def to_dict(self):
        return asdict(self)


class CostTracker:
    def __init__(self, price_table=None):
        self.price_table = price_table
        self.records = []
        self.budgets = {}   # project -> monthly budget USD

    def record(self, project, model, input_tokens, output_tokens, day):
        if not isinstance(project, str) or not project.strip():
            raise ValidationError("project must be a non-empty string")
        if not isinstance(model, str) or not model.strip():
            raise ValidationError("model must be a non-empty string")
        for label, value in (("input_tokens", input_tokens),
                             ("output_tokens", output_tokens)):
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValidationError(f"{label} must be an integer token count")
        day = validate_day(day)
        cost = cost_usd(model, input_tokens, output_tokens, self.price_table)
        rec = UsageRecord(project.strip(), model.strip(), input_tokens,
                          output_tokens, day, round(cost, 6))
        self.records.append(rec)
        return rec

    def set_budget(self, project, budget_usd):
        if not isinstance(project, str) or not project.strip():
            raise ValidationError("project must be a non-empty string")
        if budget_usd <= 0:
            raise ValidationError("budget must be positive")
        self.budgets[project.strip()] = float(budget_usd)

    def total_cost(self, month=None):
        records = self._in_month(month)
        return round(sum(r.cost for r in records), 6)

    def _in_month(self, month):
        if month is None:
            return list(self.records)
        month = validate_month(month)
        return [r for r in self.records if r.month == month]

    def _aggregate(self, key, month=None):
        out = defaultdict(float)
        for r in self._in_month(month):
            out[getattr(r, key)] += r.cost
        return {k: round(v, 6) for k, v in sorted(out.items())}

    def cost_by_project(self, month=None):
        return self._aggregate("project", month)

    def cost_by_day(self, month=None):
        return self._aggregate("day", month)

    def cost_by_model(self, month=None):
        return self._aggregate("model", month)

    def cost_by_month(self):
        return self._aggregate("month")

    def tokens_by_project(self, month=None):
        out = defaultdict(int)
        for r in self._in_month(month):
            out[r.project] += r.total_tokens
        return dict(sorted(out.items()))

    def top_projects(self, limit=5, month=None):
        ranked = sorted(self.cost_by_project(month).items(),
                        key=lambda item: -item[1])
        return [{"project": name, "cost_usd": cost}
                for name, cost in ranked[:limit]]

    def check_budgets(self, warn_at=0.8, month=None):
        if not (0.0 < warn_at <= 1.0):
            raise ValidationError("warn_at must be in (0, 1]")
        alerts = []
        spent = self.cost_by_project(month)
        for project, budget in sorted(self.budgets.items()):
            used = spent.get(project, 0.0)
            pct = used / budget if budget else 0.0
            if pct >= 1.0:
                alerts.append(BudgetAlert(project, used, budget,
                                          round(pct, 4), "exceeded", month))
            elif pct >= warn_at:
                alerts.append(BudgetAlert(project, used, budget,
                                          round(pct, 4), "warning", month))
        return alerts

    def budget_status(self, month=None, warn_at=0.8):
        """Every budgeted project, alerting or not, for dashboards."""
        spent = self.cost_by_project(month)
        rows = []
        for project, budget in sorted(self.budgets.items()):
            used = spent.get(project, 0.0)
            pct = used / budget if budget else 0.0
            level = "exceeded" if pct >= 1.0 else \
                "warning" if pct >= warn_at else "ok"
            rows.append({"project": project, "spent_usd": used,
                         "budget_usd": budget, "pct_used": round(pct, 4),
                         "level": level, "month": month})
        return rows

    def forecast_month(self, month, as_of_day=None):
        """Project month-end spend from the average daily spend so far.

        Simple and honest about it: spent / elapsed days * days in month.
        Elapsed days come from the latest record in the month unless
        as_of_day is given.
        """
        month = validate_month(month)
        year, mon = int(month[:4]), int(month[5:7])
        days_in_month = calendar.monthrange(year, mon)[1]
        records = self._in_month(month)
        spent = round(sum(r.cost for r in records), 6)
        if as_of_day is not None:
            elapsed = datetime.date.fromisoformat(validate_day(as_of_day)).day
        elif records:
            elapsed = max(int(r.day[8:10]) for r in records)
        else:
            elapsed = 0
        daily_average = spent / elapsed if elapsed else 0.0
        return {
            "month": month, "spent_usd": spent, "elapsed_days": elapsed,
            "days_in_month": days_in_month,
            "daily_average_usd": round(daily_average, 6),
            "projected_month_usd": round(daily_average * days_in_month, 6),
            "method": "average daily spend projected linearly",
        }

    def anomaly_days(self, multiplier=2.0):
        """Days whose spend is at least `multiplier` x the median day.
        Needs at least 3 days of data to mean anything."""
        by_day = self.cost_by_day()
        if len(by_day) < 3:
            return []
        median = statistics.median(by_day.values())
        if median <= 0:
            return []
        return [{"day": day, "cost_usd": cost,
                 "multiple_of_median": round(cost / median, 2)}
                for day, cost in by_day.items() if cost >= multiplier * median]

    def summary(self, month=None):
        records = self._in_month(month)
        return {
            "records": len(records),
            "total_cost_usd": self.total_cost(month),
            "month": month,
            "by_project": self.cost_by_project(month),
            "by_day": self.cost_by_day(month),
            "by_model": self.cost_by_model(month),
            "by_month": self.cost_by_month(),
            "tokens_by_project": self.tokens_by_project(month),
            "top_projects": self.top_projects(month=month),
            "budgets": self.budget_status(month=month),
        }

    def export_json(self):
        return json.dumps({"records": [asdict(r) for r in self.records],
                           "total_cost_usd": self.total_cost(),
                           "by_project": self.cost_by_project(),
                           "by_day": self.cost_by_day(),
                           "by_month": self.cost_by_month()}, indent=2)

    def export_csv(self):
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["project", "model", "input_tokens",
                         "output_tokens", "day", "cost_usd"])
        for r in self.records:
            writer.writerow([r.project, r.model, r.input_tokens,
                             r.output_tokens, r.day, f"{r.cost:.6f}"])
        return buf.getvalue()

    def import_csv(self, text):
        """Import usage rows; cost is recomputed from the price table, so a
        stale cost_usd column in the file cannot corrupt totals."""
        reader = csv.DictReader(io.StringIO(text))
        required = {"project", "model", "input_tokens", "output_tokens", "day"}
        if reader.fieldnames is None or not required <= set(reader.fieldnames):
            raise ValidationError(
                f"CSV must have columns {sorted(required)}; "
                f"got {reader.fieldnames}")
        imported = 0
        for line, row in enumerate(reader, start=2):
            try:
                self.record(row["project"], row["model"],
                            int(row["input_tokens"]), int(row["output_tokens"]),
                            row["day"])
            except (ValueError, TypeError) as exc:
                raise ValidationError(f"CSV line {line}: {exc}") from exc
            imported += 1
        return imported
