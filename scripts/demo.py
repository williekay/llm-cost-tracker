"""Offline demo with sample prices and made-up usage I wrote for the demo."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from llm_cost_tracker.pricing import SAMPLE_PRICES_AS_OF
from llm_cost_tracker.tracker import CostTracker

def main():
    print(f"LLM cost tracker demo. Prices: {SAMPLE_PRICES_AS_OF}")
    t = CostTracker()
    t.set_budget("support-bot", 0.45)
    t.set_budget("doc-search", 5.00)
    # Deterministic demo usage across 3 days, 2 projects, 3 sample models.
    rows = [
        ("support-bot", "sample-mini", 42000, 18000, "2026-12-27"),
        ("support-bot", "sample-mini", 51000, 22000, "2026-12-28"),
        ("support-bot", "sample-standard", 30000, 12000, "2026-12-28"),
        ("support-bot", "sample-mini", 48000, 20000, "2026-12-29"),
        ("doc-search", "sample-standard", 90000, 15000, "2026-12-27"),
        ("doc-search", "sample-large", 20000, 6000, "2026-12-28"),
        ("doc-search", "sample-standard", 75000, 11000, "2026-12-29"),
    ]
    for row in rows:
        t.record(*row)
    print(f"Records: {len(t.records)}  Total cost: ${t.total_cost():.4f}")
    print("By project:", {k: f"${v:.4f}" for k, v in t.cost_by_project().items()})
    print("By day:    ", {k: f"${v:.4f}" for k, v in t.cost_by_day().items()})
    print("By model:  ", {k: f"${v:.4f}" for k, v in t.cost_by_model().items()})
    print("Tokens by project:", t.tokens_by_project())
    for a in t.check_budgets():
        print(f"BUDGET {a.level.upper()}: {a.project} spent ${a.spent_usd:.4f} "
              f"of ${a.budget_usd:.2f} ({a.pct_used:.1%})")
    print("\nCSV export (first 3 lines):")
    print("\n".join(t.export_csv().splitlines()[:3]))

if __name__ == "__main__":
    main()
