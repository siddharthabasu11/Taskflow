PYTHON := .venv/bin/python
WORKERS ?= 2

.PHONY: start stop restart logs status test infra migrate scale build

start:
	@JWT_SECRET="$$(cat .jwt_secret)" docker compose up -d --wait --scale worker=$(WORKERS)

stop:
	docker compose stop

restart:
	$(MAKE) stop
	$(MAKE) start

build:
	docker compose build

logs:
	docker compose logs -f

status:
	docker compose ps -a

infra:
	docker compose up -d --wait postgres redis

migrate: infra
	$(PYTHON) -m alembic upgrade head

test: infra
	$(PYTHON) -m pytest tests/ -v

scale:
	@JWT_SECRET="$$(cat .jwt_secret)" docker compose up -d --scale worker=$(WORKERS) worker