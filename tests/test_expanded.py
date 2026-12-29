import json
import os
import tempfile
import unittest

from llm_cost_tracker import (
    CostTracker, Settings, TrackerService, load_price_table,
    price_table_from_dict,
)
from llm_cost_tracker.cli import main as cli_main
from llm_cost_tracker.errors import ConfigError, ValidationError
from llm_cost_tracker.service import DEMO_ROWS
from llm_cost_tracker.storage import UsageRepository


def demo_tracker():
    tracker = CostTracker()
    tracker.set_budget("support-bot", 0.45)
    tracker.set_budget("doc-search", 5.00)
    for row in DEMO_ROWS:
        tracker.record(*row)
    return tracker


class ValidationTests(unittest.TestCase):
    def test_record_validation(self):
        tracker = CostTracker()
        with self.assertRaises(ValidationError):
            tracker.record("", "sample-mini", 1, 1, "2026-12-29")
        with self.assertRaises(ValidationError):
            tracker.record("p", "sample-mini", 1.5, 1, "2026-12-29")
        with self.assertRaises(ValidationError):
            tracker.record("p", "sample-mini", 1, 1, "29-12-2026")
        with self.assertRaises(ValidationError):
            tracker.record("p", "sample-mini", -1, 1, "2026-12-29")

    def test_price_table_from_dict_and_file(self):
        table = price_table_from_dict(
            {"my-model": {"input_usd_per_1k": 0.001, "output_usd_per_1k": 0.002},
             "other": [0.003, 0.004]})
        tracker = CostTracker(price_table=table)
        record = tracker.record("p", "my-model", 1000, 1000, "2026-12-29")
        self.assertAlmostEqual(record.cost, 0.003)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "prices.json")
            with open(path, "w") as fh:
                json.dump({"my-model": [0.001, 0.002]}, fh)
            self.assertIn("my-model", load_price_table(path))
        with self.assertRaises(ValidationError):
            price_table_from_dict({"bad": {"input_usd_per_1k": -1,
                                           "output_usd_per_1k": 0}})
        with self.assertRaises(ValidationError):
            load_price_table("/nonexistent/prices.json")


class AggregationTests(unittest.TestCase):
    def test_month_aggregation_and_top_projects(self):
        tracker = demo_tracker()
        tracker.record("support-bot", "sample-mini", 10000, 5000, "2027-01-05")
        self.assertEqual(set(tracker.cost_by_month()), {"2026-12", "2027-01"})
        self.assertAlmostEqual(tracker.total_cost(month="2026-12"), 1.8615, places=4)
        top = tracker.top_projects(limit=1)
        self.assertEqual(top[0]["project"], "doc-search")

    def test_monthly_budget_resets_by_month(self):
        tracker = demo_tracker()
        december = tracker.check_budgets(month="2026-12")
        self.assertEqual([a.project for a in december], ["support-bot"])
        self.assertEqual(december[0].level, "warning")
        # No January spend yet: the same monthly budget does not alert.
        self.assertEqual(tracker.check_budgets(month="2027-01"), [])
        status = tracker.budget_status(month="2027-01")
        self.assertTrue(all(row["level"] == "ok" for row in status))

    def test_forecast_linear_projection(self):
        tracker = demo_tracker()
        forecast = tracker.forecast_month("2026-12")
        self.assertEqual(forecast["elapsed_days"], 29)
        self.assertEqual(forecast["days_in_month"], 31)
        self.assertGreater(forecast["projected_month_usd"],
                           forecast["spent_usd"])
        empty = tracker.forecast_month("2027-02")
        self.assertEqual(empty["projected_month_usd"], 0.0)

    def test_anomaly_days(self):
        tracker = CostTracker()
        for day in ("2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"):
            tracker.record("p", "sample-mini", 10000, 5000, day)
        tracker.record("p", "sample-large", 500000, 200000, "2026-12-05")
        anomalies = tracker.anomaly_days()
        self.assertEqual([a["day"] for a in anomalies], ["2026-12-05"])
        self.assertEqual(CostTracker().anomaly_days(), [])

    def test_import_csv_recomputes_cost(self):
        tracker = CostTracker()
        text = ("project,model,input_tokens,output_tokens,day,cost_usd\n"
                "alpha,sample-mini,1000,1000,2026-12-29,999.0\n")
        self.assertEqual(tracker.import_csv(text), 1)
        self.assertAlmostEqual(tracker.total_cost(), 0.002)  # not 999
        with self.assertRaises(ValidationError):
            tracker.import_csv("project,model\nalpha,sample-mini\n")
        with self.assertRaises(ValidationError):
            tracker.import_csv(
                "project,model,input_tokens,output_tokens,day\n"
                "alpha,sample-mini,many,1,2026-12-29\n")

    def test_summary_shape(self):
        summary = demo_tracker().summary(month="2026-12")
        self.assertEqual(summary["records"], 7)
        self.assertIn("by_month", summary)
        self.assertEqual(summary["budgets"][0]["project"], "doc-search")


class ServiceAndStorageTests(unittest.TestCase):
    def setUp(self):
        self.service = TrackerService(repository=UsageRepository(":memory:"))

    def test_seed_summary_budgets_forecast(self):
        self.assertEqual(self.service.seed_demo()["seeded"], 7)
        self.assertEqual(self.service.seed_demo()["seeded"], 0)
        summary = self.service.summary(month="2026-12")
        self.assertAlmostEqual(summary["total_cost_usd"], 1.8615, places=4)
        self.assertIn("sample prices", summary["prices"])
        alerts = self.service.budgets(month="2026-12")["alerts"]
        self.assertEqual(alerts[0]["level"], "warning")
        self.assertGreater(
            self.service.forecast("2026-12")["projected_month_usd"], 1.8615)
        self.assertEqual(self.service.health()["records"], 7)

    def test_record_list_filters_and_pagination(self):
        self.service.seed_demo()
        page = self.service.repository.list_records(
            limit=2, offset=0, project="support-bot")
        self.assertEqual(page["total"], 4)
        self.assertEqual(len(page["items"]), 2)
        ranged = self.service.repository.list_records(
            day_from="2026-12-28", day_to="2026-12-28")
        self.assertEqual(ranged["total"], 3)

    def test_persistence_across_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "costs.db")
            first = TrackerService(repository=UsageRepository(path))
            first.seed_demo()
            second = TrackerService(repository=UsageRepository(path))
            self.assertAlmostEqual(second.summary()["total_cost_usd"],
                                   1.8615, places=4)
            self.assertEqual(second.budgets(month="2026-12")["alerts"][0]
                             ["project"], "support-bot")

    def test_import_export_round_trip(self):
        self.service.seed_demo()
        csv_text = self.service.export_csv()
        other = TrackerService(repository=UsageRepository(":memory:"))
        self.assertEqual(other.import_csv(csv_text), 7)
        self.assertAlmostEqual(other.summary()["total_cost_usd"], 1.8615, places=4)
        self.assertEqual(json.loads(other.export_json())["records"].__len__(), 7)

    def test_config_validation(self):
        settings = Settings.from_env({"LCT_BUDGET_WARN_AT": "0.9"})
        self.assertEqual(settings.budget_warn_at, 0.9)
        with self.assertRaises(ConfigError):
            Settings(budget_warn_at=0)
        with self.assertRaises(ConfigError):
            Settings.from_env({"LCT_BUDGET_WARN_AT": "soon"})


class CliTests(unittest.TestCase):
    def test_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = os.path.join(tmp, "costs.db")
            self.assertEqual(cli_main(["--db", db, "seed"]), 0)
            self.assertEqual(cli_main([
                "--db", db, "add", "support-bot", "sample-mini",
                "1000", "500", "2026-12-30"]), 0)
            self.assertEqual(cli_main(
                ["--db", db, "list", "--project", "support-bot"]), 0)
            self.assertEqual(cli_main(
                ["--db", db, "summary", "--month", "2026-12"]), 0)
            self.assertEqual(cli_main(
                ["--db", db, "set-budget", "support-bot", "0.40"]), 0)
            self.assertEqual(cli_main(
                ["--db", db, "budgets", "--month", "2026-12"]), 0)
            self.assertEqual(cli_main(["--db", db, "forecast", "2026-12"]), 0)
            self.assertEqual(cli_main(["--db", db, "anomalies"]), 0)
            self.assertEqual(cli_main(["--db", db, "prices"]), 0)
            self.assertEqual(cli_main(["--db", db, "health"]), 0)
            out = os.path.join(tmp, "export.csv")
            self.assertEqual(cli_main(
                ["--db", db, "export", "--format", "csv", "--out", out]), 0)
            self.assertTrue(os.path.exists(out))
            self.assertEqual(cli_main(["--db", db, "import", out]), 0)
            self.assertEqual(cli_main([
                "--db", db, "add", "p", "unknown-model", "1", "1",
                "2026-12-30"]), 2)


if __name__ == "__main__":
    unittest.main()


class ExtraCoverageTests(unittest.TestCase):
    def test_budget_status_levels(self):
        tracker = demo_tracker()
        status = {r["project"]: r["level"]
                  for r in tracker.budget_status(month="2026-12")}
        self.assertEqual(status, {"doc-search": "ok", "support-bot": "warning"})
        tracker.set_budget("support-bot", 0.10)
        self.assertEqual(tracker.check_budgets(month="2026-12")[0].level,
                         "exceeded")

    def test_cost_by_model_and_tokens_month_filter(self):
        tracker = demo_tracker()
        tracker.record("alpha", "sample-mini", 1000, 1000, "2027-01-01")
        self.assertNotIn("alpha", tracker.tokens_by_project(month="2026-12"))
        self.assertIn("alpha", tracker.tokens_by_project(month="2027-01"))
        self.assertAlmostEqual(
            sum(tracker.cost_by_model(month="2026-12").values()), 1.8615,
            places=4)

    def test_forecast_as_of_day(self):
        tracker = demo_tracker()
        forecast = tracker.forecast_month("2026-12", as_of_day="2026-12-10")
        self.assertEqual(forecast["elapsed_days"], 10)
        self.assertAlmostEqual(forecast["daily_average_usd"], 0.18615, places=5)

    def test_unknown_model_typed_error(self):
        from llm_cost_tracker.errors import UnknownModelError
        with self.assertRaises(UnknownModelError):
            demo_tracker().record("p", "nope", 1, 1, "2026-12-29")
        with self.assertRaises(KeyError):  # builtin compatibility
            demo_tracker().record("p", "nope", 1, 1, "2026-12-29")

    def test_service_prices_and_anomalies(self):
        service = TrackerService(repository=UsageRepository(":memory:"))
        service.seed_demo()
        prices = service.prices()
        self.assertEqual(len(prices["models"]), 3)
        self.assertIn("sample", prices["label"])
        self.assertEqual(service.anomalies()["anomaly_days"], [])

    def test_list_records_model_filter(self):
        service = TrackerService(repository=UsageRepository(":memory:"))
        service.seed_demo()
        page = service.repository.list_records(model="sample-large")
        self.assertEqual(page["total"], 1)
        self.assertEqual(page["items"][0]["project"], "doc-search")

    def test_export_json_includes_month(self):
        data = json.loads(demo_tracker().export_json())
        self.assertAlmostEqual(data["by_month"]["2026-12"], 1.8615, places=4)
