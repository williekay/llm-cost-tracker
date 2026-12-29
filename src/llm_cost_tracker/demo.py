"""Offline demo with sample prices and synthetic usage I wrote for it.

Shows aggregation across project/day/model/month, the monthly budget
warning, a linear month-end forecast, and persistence through SQLite.
"""
from .pricing import SAMPLE_PRICES_AS_OF
from .service import DEMO_BUDGETS, DEMO_ROWS, TrackerService
from .storage import UsageRepository
from .tracker import CostTracker


def run_demo():
    print(f"LLM cost tracker demo. Prices: {SAMPLE_PRICES_AS_OF}")
    print("Usage rows are synthetic numbers I wrote for the demo.")
    tracker = CostTracker()
    for project, budget in DEMO_BUDGETS.items():
        tracker.set_budget(project, budget)
    for row in DEMO_ROWS:
        tracker.record(*row)
    print(f"Records: {len(tracker.records)}  Total cost: ${tracker.total_cost():.4f}")
    print("By project:", {k: f"${v:.4f}" for k, v in tracker.cost_by_project().items()})
    print("By day:    ", {k: f"${v:.4f}" for k, v in tracker.cost_by_day().items()})
    print("By model:  ", {k: f"${v:.4f}" for k, v in tracker.cost_by_model().items()})
    print("By month:  ", {k: f"${v:.4f}" for k, v in tracker.cost_by_month().items()})
    print("Tokens by project:", tracker.tokens_by_project())
    for alert in tracker.check_budgets(month="2026-12"):
        print(f"BUDGET {alert.level.upper()}: {alert.project} spent "
              f"${alert.spent_usd:.4f} of ${alert.budget_usd:.2f} "
              f"({alert.pct_used:.1%}) in {alert.month}")
    forecast = tracker.forecast_month("2026-12")
    print(f"Forecast 2026-12: spent ${forecast['spent_usd']:.4f} over "
          f"{forecast['elapsed_days']} elapsed days, projected month-end "
          f"${forecast['projected_month_usd']:.4f} ({forecast['method']})")
    print(f"Anomaly days (>=2x median): {tracker.anomaly_days()}")
    print("\nCSV export (first 3 lines):")
    print("\n".join(tracker.export_csv().splitlines()[:3]))

    service = TrackerService(repository=UsageRepository(":memory:"))
    print(f"\npersistent service seed: {service.seed_demo()}")
    print(f"persistent summary total: ${service.summary()['total_cost_usd']:.4f}, "
          f"health: {service.health()}")


if __name__ == "__main__":
    run_demo()
