import json, unittest
from llm_cost_tracker.pricing import cost_usd
from llm_cost_tracker.tracker import CostTracker

class TestPricing(unittest.TestCase):
    def test_cost_math(self):
        # sample-mini: 0.0005 in / 0.0015 out per 1k
        self.assertAlmostEqual(cost_usd("sample-mini", 1000, 1000), 0.002)
        self.assertAlmostEqual(cost_usd("sample-large", 0, 0), 0.0)
    def test_unknown_model_and_negative_tokens(self):
        with self.assertRaises(KeyError): cost_usd("nope", 1, 1)
        with self.assertRaises(ValueError): cost_usd("sample-mini", -1, 0)

class TestTracker(unittest.TestCase):
    def setUp(self):
        self.t = CostTracker()
        self.t.record("alpha", "sample-mini", 10000, 5000, "2026-12-28")
        self.t.record("alpha", "sample-standard", 2000, 1000, "2026-12-29")
        self.t.record("beta", "sample-mini", 4000, 2000, "2026-12-29")
    def test_aggregation_by_project_and_day(self):
        by_p, by_d = self.t.cost_by_project(), self.t.cost_by_day()
        self.assertEqual(set(by_p), {"alpha", "beta"})
        self.assertAlmostEqual(sum(by_p.values()), self.t.total_cost(), places=5)
        self.assertAlmostEqual(sum(by_d.values()), self.t.total_cost(), places=5)
    def test_tokens_by_project(self):
        self.assertEqual(self.t.tokens_by_project()["alpha"], 18000)
    def test_budget_warning_and_exceeded(self):
        self.t.set_budget("alpha", self.t.cost_by_project()["alpha"] / 0.9)
        alerts = self.t.check_budgets()
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0].level, "warning")
        self.t.set_budget("alpha", 0.001)
        self.assertEqual(self.t.check_budgets()[0].level, "exceeded")
    def test_no_alert_under_budget(self):
        self.t.set_budget("beta", 100.0)
        self.assertEqual(self.t.check_budgets(), [])
    def test_invalid_budget(self):
        with self.assertRaises(ValueError): self.t.set_budget("x", 0)
    def test_csv_export_shape(self):
        lines = self.t.export_csv().splitlines()
        self.assertEqual(lines[0], "project,model,input_tokens,output_tokens,day,cost_usd")
        self.assertEqual(len(lines), 4)
    def test_json_export_roundtrip(self):
        data = json.loads(self.t.export_json())
        self.assertEqual(len(data["records"]), 3)
        self.assertAlmostEqual(data["total_cost_usd"], self.t.total_cost())

if __name__ == "__main__":
    unittest.main()
