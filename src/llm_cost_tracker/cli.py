"""CLI: seed synthetic data, record usage, summarise, budgets, forecast,
import/export. Sample prices unless --prices points at a JSON table.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

from .config import Settings
from .demo import run_demo
from .errors import TrackerError
from .pricing import load_price_table
from .service import TrackerService
from .storage import UsageRepository


def main(argv=None):
    parser = argparse.ArgumentParser(prog="llm-cost-tracker")
    parser.add_argument("--db", default=None)
    parser.add_argument("--prices", default=None,
                        help="JSON price table file (default: sample prices)")
    parser.add_argument("--json", action="store_true")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("demo")
    sub.add_parser("seed", help="synthetic demo rows + budgets (fresh db)")
    add = sub.add_parser("add")
    add.add_argument("project")
    add.add_argument("model")
    add.add_argument("input_tokens", type=int)
    add.add_argument("output_tokens", type=int)
    add.add_argument("day", help="YYYY-MM-DD")
    listing = sub.add_parser("list")
    listing.add_argument("--limit", type=int, default=50)
    listing.add_argument("--offset", type=int, default=0)
    listing.add_argument("--project", default=None)
    listing.add_argument("--model", default=None)
    listing.add_argument("--from", dest="day_from", default=None)
    listing.add_argument("--to", dest="day_to", default=None)
    summary = sub.add_parser("summary")
    summary.add_argument("--month", default=None, help="YYYY-MM")
    budget = sub.add_parser("set-budget")
    budget.add_argument("project")
    budget.add_argument("monthly_budget_usd", type=float)
    budgets = sub.add_parser("budgets")
    budgets.add_argument("--month", default=None)
    forecast = sub.add_parser("forecast")
    forecast.add_argument("month", help="YYYY-MM")
    forecast.add_argument("--as-of", default=None, help="YYYY-MM-DD")
    anomalies = sub.add_parser("anomalies")
    anomalies.add_argument("--multiplier", type=float, default=2.0)
    import_cmd = sub.add_parser("import")
    import_cmd.add_argument("path", help="CSV with project,model,input_tokens,output_tokens,day")
    export = sub.add_parser("export")
    export.add_argument("--format", choices=["csv", "json"], default="csv")
    export.add_argument("--out", default=None)
    sub.add_parser("prices")
    sub.add_parser("health")

    args = parser.parse_args(argv)
    if args.command is None or args.command == "demo":
        run_demo()
        return 0
    settings = Settings.from_env()
    if args.db or args.prices:
        settings = Settings(
            database_path=args.db or settings.database_path,
            prices_path=args.prices or settings.prices_path,
            budget_warn_at=settings.budget_warn_at,
            log_level=settings.log_level)
    service = TrackerService(
        settings=settings,
        repository=UsageRepository(settings.database_path),
        price_table=load_price_table(args.prices) if args.prices else None)
    try:
        if args.command == "seed":
            print(json.dumps(service.seed_demo(), indent=2))
        elif args.command == "add":
            record_id, record = service.record(
                args.project, args.model, args.input_tokens,
                args.output_tokens, args.day)
            print(json.dumps({"id": record_id, **record.to_dict()}, indent=2))
        elif args.command == "list":
            print(json.dumps(service.repository.list_records(
                args.limit, args.offset, args.project, args.model,
                args.day_from, args.day_to), indent=2))
        elif args.command == "summary":
            print(json.dumps(service.summary(month=args.month), indent=2))
        elif args.command == "set-budget":
            print(json.dumps(service.set_budget(
                args.project, args.monthly_budget_usd), indent=2))
        elif args.command == "budgets":
            print(json.dumps(service.budgets(month=args.month), indent=2))
        elif args.command == "forecast":
            print(json.dumps(service.forecast(args.month, args.as_of), indent=2))
        elif args.command == "anomalies":
            print(json.dumps(service.anomalies(args.multiplier), indent=2))
        elif args.command == "import":
            text = pathlib.Path(args.path).read_text(encoding="utf-8")
            print(json.dumps({"imported": service.import_csv(text)}, indent=2))
        elif args.command == "export":
            text = service.export_csv() if args.format == "csv" \
                else service.export_json()
            if args.out:
                pathlib.Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out, "format": args.format},
                                 indent=2))
            else:
                print(text)
        elif args.command == "prices":
            print(json.dumps(service.prices(), indent=2))
        elif args.command == "health":
            print(json.dumps(service.health(), indent=2))
    except TrackerError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
