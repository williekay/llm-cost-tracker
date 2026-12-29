.PHONY: test demo run docker-build docker-run clean

test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v

demo:
	python3 scripts/demo.py

run:
	PYTHONPATH=src python3 -m llm_cost_tracker

docker-build:
	docker build -t llm-cost-tracker .

docker-run:
	docker run --rm llm-cost-tracker

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
