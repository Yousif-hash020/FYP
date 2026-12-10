.PHONY: bootstrap dev fmt lint build typecheck test-unit test-integration test-contract test-security test-e2e test-ai test-load test-all smoke migrate-up backup-test verify-sprint model-status test-model-contracts model-verify model-smoke

bootstrap:
	python scripts/tasks.py bootstrap

dev:
	python scripts/tasks.py dev

fmt:
	python scripts/tasks.py fmt

lint:
	python scripts/tasks.py lint

build:
	python scripts/tasks.py build

typecheck:
	python scripts/tasks.py typecheck

test-unit:
	python scripts/tasks.py test-unit

test-integration:
	python scripts/tasks.py test-integration

test-contract:
	python scripts/tasks.py test-contract

test-security:
	python scripts/tasks.py test-security

test-images:
	python scripts/tasks.py test-images

test-e2e:
	python scripts/tasks.py test-e2e

test-ai:
	python scripts/tasks.py test-ai

test-load:
	python scripts/tasks.py test-load

test-all:
	python scripts/tasks.py test-all

smoke:
	python scripts/tasks.py smoke

migrate-up:
	python scripts/tasks.py migrate-up

backup-test:
	python scripts/tasks.py backup-test

verify-sprint:
	python scripts/tasks.py verify-sprint --sprint $(SPRINT)

model-status:
	python scripts/tasks.py model-status

test-model-contracts:
	python scripts/tasks.py test-model-contracts

model-verify:
	python scripts/tasks.py model-verify --bundle "$(BUNDLE)"

model-smoke:
	python scripts/tasks.py model-smoke --task "$(TASK)" --bundle "$(BUNDLE)"

