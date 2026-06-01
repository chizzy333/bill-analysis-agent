PYTHON ?= python3
HOST ?= 127.0.0.1
PORT ?= 8000
BASE_URL ?= http://$(HOST):$(PORT)
ENV_FILE ?= .envrc
REAL_BILL ?= $(CURDIR)/instance_bill_detail_20260525143515_12743_6f8baeaf-f58d-4cd0-9681-50f0032143f3_0.csv
SAMPLE_BILL ?= $(CURDIR)/tests/fixtures/huawei_sample.csv
AMOUNT_FIELD ?= 应付金额(¥)
LOAD_ENV = set -a; [ ! -f "$(ENV_FILE)" ] || . ./$(ENV_FILE); set +a;

.PHONY: help install db-init env-check test test-core test-api dev api api-prod health analyze-real analyze-sample upload-real flow clean

help:
	@printf '%s\n' 'Targets:'
	@printf '  %-16s %s\n' 'install' 'Install project dependencies into the active Python environment'
	@printf '  %-16s %s\n' 'db-init' 'Create MySQL tables using BILL_DB_* environment variables'
	@printf '  %-16s %s\n' 'env-check' 'Print loaded database env without revealing the password'
	@printf '  %-16s %s\n' 'test' 'Run the full pytest suite'
	@printf '  %-16s %s\n' 'test-core' 'Run deterministic bill analysis tests'
	@printf '  %-16s %s\n' 'test-api' 'Run FastAPI endpoint tests'
	@printf '  %-16s %s\n' 'dev' 'Start local API and load .envrc first'
	@printf '  %-16s %s\n' 'api' 'Start local API with reload and load .envrc first'
	@printf '  %-16s %s\n' 'api-prod' 'Alias for dev'
	@printf '  %-16s %s\n' 'health' 'Call the running API health endpoint'
	@printf '  %-16s %s\n' 'analyze-real' 'Analyze the real bill through the running API'
	@printf '  %-16s %s\n' 'analyze-sample' 'Analyze the sample bill through the running API'
	@printf '  %-16s %s\n' 'upload-real' 'Upload the real bill through the running API'
	@printf '  %-16s %s\n' 'flow' 'Prompt for a bill file and run upload + analysis'
	@printf '  %-16s %s\n' 'clean' 'Remove local Python/test caches'

install:
	$(PYTHON) -m ensurepip --upgrade
	$(PYTHON) -m pip install -e . --no-build-isolation

db-init:
	$(LOAD_ENV) $(PYTHON) -c "from app.bill_analysis.persistence import MysqlRepository; MysqlRepository.from_env().init_schema(); print('mysql schema initialized')"

env-check:
	$(LOAD_ENV) $(PYTHON) -c "import os; print('BILL_DB_HOST=' + str(os.getenv('BILL_DB_HOST'))); print('BILL_DB_PORT=' + str(os.getenv('BILL_DB_PORT'))); print('BILL_DB_USER=' + str(os.getenv('BILL_DB_USER'))); print('BILL_DB_PASSWORD_SET=' + str(bool(os.getenv('BILL_DB_PASSWORD')))); print('BILL_DB_NAME=' + str(os.getenv('BILL_DB_NAME')))"

test:
	$(PYTHON) -m pytest

test-core:
	$(PYTHON) -m pytest tests/test_bill_analysis_core.py

test-api:
	$(PYTHON) -m pytest tests/test_api.py

api:
	$(LOAD_ENV) $(PYTHON) -m uvicorn app.main:app --host $(HOST) --port $(PORT) --reload

dev:
	$(LOAD_ENV) $(PYTHON) -m uvicorn app.main:app --host $(HOST) --port $(PORT)

api-prod: dev

health:
	$(LOAD_ENV) curl -s $(BASE_URL)/health
	@printf '\n'

analyze-real:
	$(LOAD_ENV) curl -s -X POST $(BASE_URL)/analysis/file \
		-H 'Content-Type: application/json' \
		-d '{"file_path":"$(REAL_BILL)","amount_field":"$(AMOUNT_FIELD)","run_id":"run_make_real_bill"}'
	@printf '\n'

analyze-sample:
	$(LOAD_ENV) curl -s -X POST $(BASE_URL)/analysis/file \
		-H 'Content-Type: application/json' \
		-d '{"file_path":"$(SAMPLE_BILL)","amount_field":"$(AMOUNT_FIELD)","run_id":"run_make_sample_bill"}'
	@printf '\n'

upload-real:
	$(LOAD_ENV) curl -s -X POST $(BASE_URL)/files/upload \
		-F "file=@$(REAL_BILL);type=text/csv"
	@printf '\n'

flow:
	$(LOAD_ENV) $(PYTHON) scripts/run_flow.py --base-url $(BASE_URL) --amount-field "$(AMOUNT_FIELD)"

clean:
	find . -type d \( -name __pycache__ -o -name .pytest_cache \) -prune -exec rm -rf {} +
