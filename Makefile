.PHONY: dev migrate seed-dev

dev:
	uv run --env-file .env uvicorn practice.main:app --reload

migrate:
	uv run --env-file .env alembic upgrade head

seed-dev:
	uv run --env-file .env sh -ec '\
		: "$${DEV_USER_PASSWORD_HASH:?Set DEV_USER_PASSWORD_HASH in .env}"; \
		: "$${DEV_ADMIN_PASSWORD_HASH:?Set DEV_ADMIN_PASSWORD_HASH in .env}"; \
		exec psql -X -v ON_ERROR_STOP=1 -f scripts/seed_dev_users.sql'
