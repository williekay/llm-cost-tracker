"""Usage records, aggregation, budget alerts, export."""
import csv, io, json
from collections import defaultdict
from dataclasses import dataclass, asdict
from .pricing import cost_usd

@dataclass(frozen=True)
class UsageRecord:
    project: str
    model: str
    input_tokens: int
    output_tokens: int
    day: str            # ISO date, e.g. 2026-12-29
    cost: float = 0.0   # filled by the tracker when recorded

@dataclass(frozen=True)
class BudgetAlert:
    project: str
    spent_usd: float
    budget_usd: float
    pct_used: float
    level: str          # warning (>=80%) | exceeded (>=100%)

class CostTracker:
    def __init__(self, price_table=None):
        self.price_table = price_table
        self.records = []
        self.budgets = {}   # project -> monthly budget USD

    def record(self, project, model, input_tokens, output_tokens, day):
        cost = cost_usd(model, input_tokens, output_tokens, self.price_table)
        rec = UsageRecord(project, model, input_tokens, output_tokens, day, round(cost, 6))
        self.records.append(rec)
        return rec

    def set_budget(self, project, budget_usd):
        if budget_usd <= 0:
            raise ValueError("budget must be positive")
        self.budgets[project] = float(budget_usd)

    def total_cost(self):
        return round(sum(r.cost for r in self.records), 6)

    def _aggregate(self, key):
        out = defaultdict(float)
        for r in self.records:
            out[getattr(r, key)] += r.cost
        return {k: round(v, 6) for k, v in sorted(out.items())}

    def cost_by_project(self): return self._aggregate("project")
    def cost_by_day(self): return self._aggregate("day")
    def cost_by_model(self): return self._aggregate("model")

    def tokens_by_project(self):
        out = defaultdict(int)
        for r in self.records:
            out[r.project] += r.input_tokens + r.output_tokens
        return dict(sorted(out.items()))

    def check_budgets(self, warn_at=0.8):
        alerts = []
        spent = self.cost_by_project()
        for project, budget in sorted(self.budgets.items()):
            used = spent.get(project, 0.0)
            pct = used / budget if budget else 0.0
            if pct >= 1.0:
                alerts.append(BudgetAlert(project, used, budget, round(pct, 4), "exceeded"))
            elif pct >= warn_at:
                alerts.append(BudgetAlert(project, used, budget, round(pct, 4), "warning"))
        return alerts

    def export_json(self):
        return json.dumps({"records": [asdict(r) for r in self.records],
                           "total_cost_usd": self.total_cost(),
                           "by_project": self.cost_by_project(),
                           "by_day": self.cost_by_day()}, indent=2)

    def export_csv(self):
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["project", "model", "input_tokens", "output_tokens", "day", "cost_usd"])
        for r in self.records:
            writer.writerow([r.project, r.model, r.input_tokens, r.output_tokens, r.day, f"{r.cost:.6f}"])
        return buf.getvalue()
