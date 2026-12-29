.PHONY: setup build up down test lint typecheck security evaluate verify demo evidence clean loop loop-status loop-resume master-loop master-loop-dry-run master-loop-resume video video-dry-run

PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
export PATH := $(CURDIR)/.venv/bin:$(PATH)
COMPOSE ?= $(if $(shell command -v docker-compose 2>/dev/null),docker-compose,docker compose)
# Extra options for "make up", for example UP_FLAGS="--detach --wait".
UP_FLAGS ?=
DOCKER_BUILDKIT := 0
COMPOSE_DOCKER_CLI_BUILD := 0
export DOCKER_BUILDKIT COMPOSE_DOCKER_CLI_BUILD

setup:
	python3 -m venv .venv
	.venv/bin/python -m pip install --upgrade pip==26.2 setuptools==84.2.1 wheel==0.47.0
	.venv/bin/python -m pip install -e ".[dev]" -c constraints.txt

build:
	$(COMPOSE) --profile demo build

up:
	$(COMPOSE) --profile demo up --build $(UP_FLAGS)

down:
	$(COMPOSE) --profile demo down

test:
	pytest

lint:
	$(PYTHON) scripts/verify.py --only lint

typecheck:
	$(PYTHON) scripts/verify.py --only typecheck

security:
	$(PYTHON) scripts/verify.py --only security

evaluate:
	$(PYTHON) scripts/run_evaluation.py

verify:
	$(PYTHON) scripts/verify.py

demo:
	$(PYTHON) scripts/run_demo.py

# Renews the versioned reports in evidence/. "make verify" itself only writes to runtime/.
evidence: verify demo
	$(PYTHON) scripts/build_evidence_bundle.py --publish

clean:
	$(PYTHON) scripts/safe_clean.py

loop:
	./scripts/autonomous_build.sh

loop-status:
	$(PYTHON) loop/controller.py status

loop-resume:
	$(PYTHON) loop/controller.py run

master-loop:
	./run_loop.sh

master-loop-dry-run:
	./run_loop.sh --dry-run

master-loop-resume:
	./run_loop.sh --resume

video:
	./video/build_demo.sh

video-dry-run:
	./video/build_demo.sh --dry-run
