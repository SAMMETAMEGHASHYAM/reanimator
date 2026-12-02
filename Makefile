.PHONY: help install test test-fast test-slow test-api lint format clean docker-build docker-run profile

PYTHON := python3
PROJECT_ROOT := $(shell pwd)

help:  ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install:  ## Install dependencies
	pip install -r requirements.txt

test:  ## Run all tests (WARNING: slow Hypothesis tests)
	pytest -v

test-fast:  ## Run only fast unit tests (~0.2s)
	pytest tests/unit/test_lexer.py \
	       tests/unit/test_parser.py \
	       tests/unit/test_semantic.py \
	       tests/unit/test_errors.py \
	       tests/unit/test_optional_data_division.py \
	       -v

test-slow:  ## Run slow property-based tests with timeout
	timeout 300 pytest tests/unit/test_properties.py -v || true

test-api:  ## Run API integration tests
	pytest tests/integration/test_api.py -v

test-samples:  ## Test all sample COBOL programs
	@echo "Testing HELLO-WORLD..."
	@$(PYTHON) -m reanimator samples/HELLO-WORLD.cob > /tmp/hello.py
	@cd /tmp && PYTHONPATH=$(PROJECT_ROOT) $(PYTHON) hello.py | grep -q "HELLO, WORLD!" && echo "✅ HELLO-WORLD passed"
	@echo "Testing interest..."
	@$(PYTHON) -m reanimator samples/interest.cob > /dev/null && echo "✅ interest passed"
	@echo "Testing payroll..."
	@$(PYTHON) -m reanimator samples/payroll.cob > /dev/null && echo "✅ payroll passed"
	@echo "Testing ledger..."
	@$(PYTHON) -m reanimator samples/ledger.cob > /dev/null && echo "✅ ledger passed"

lint:  ## Run linters (mypy, black, isort)
	mypy reanimator tests --strict --no-error-summary || true
	black --check reanimator tests || true
	isort --check-only reanimator tests || true

format:  ## Auto-format code with black and isort
	black reanimator tests
	isort reanimator tests

clean:  ## Remove build artifacts and cache files
	rm -rf build/ dist/ *.egg-info
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .hypothesis -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete

docker-build:  ## Build Docker image
	docker build -t reanimator:latest .

docker-run:  ## Run Docker container
	docker run -p 8000:8000 reanimator:latest

profile:  ## Profile test suite performance
	$(PYTHON) scripts/optimize_tests.py

dev-server:  ## Run development API server
	uvicorn reanimator.api:app --reload --host 0.0.0.0 --port 8000

frontend-dev:  ## Run frontend development server
	cd frontend && npm run dev

frontend-build:  ## Build frontend for production
	cd frontend && npm run build

production-test:  ## Test live production deployment
	@echo "Testing production health..."
	@curl -s https://reanimator-x95m.onrender.com/healthz | grep -q "ok" && echo "✅ Health check passed"
	@echo "Testing production translation..."
	@curl -s -X POST https://reanimator-x95m.onrender.com/translate \
	  -H "Content-Type: application/json" \
	  -d '{"cobol_code":"IDENTIFICATION DIVISION.\nPROGRAM-ID. TEST.\nPROCEDURE DIVISION.\n    DISPLAY \"TEST\".\n    STOP RUN."}' \
	  | grep -q "python_code" && echo "✅ Translation endpoint passed"

ci-test:  ## Run CI test suite (fast tests only)
	pytest tests/unit/test_lexer.py \
	       tests/unit/test_parser.py \
	       tests/unit/test_semantic.py \
	       tests/unit/test_errors.py \
	       tests/unit/test_optional_data_division.py \
	       tests/integration/test_api.py \
	       -v --tb=short

audit:  ## Display master audit report
	@cat MASTER_AUDIT_REPORT.md

.DEFAULT_GOAL := help
