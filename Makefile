.PHONY: setup up down db-migrate test test-unit test-db test-ui build verify backup
setup:
	python3 scripts/setup.py
up: setup
	./scripts/compose up -d --wait db
	python3 scripts/migrate.py
	./scripts/compose up -d --build web api
down:
	./scripts/compose down
db-migrate:
	python3 scripts/migrate.py
build:
	./scripts/compose build web etl
test-unit:
	./scripts/compose run --rm --no-deps --entrypoint python etl -m unittest discover -s etl/tests -v
test-db:
	python3 scripts/integration.py
test-ui:
	./scripts/compose run --rm --no-deps node run check
test: test-unit test-db test-ui
verify:
	python3 scripts/verify.py
backup:
	python3 scripts/backup.py
