"""Offline demo with sample prices and synthetic usage."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from llm_cost_tracker.demo import run_demo

if __name__ == "__main__":
    run_demo()
