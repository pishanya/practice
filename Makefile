.PHONY: dev migrate migration-new migration-status migration-rollback seed-dev

DBMATE ?= dbmate
DBMATE_CMD = $(DBMATE) --migrations-dir ./migrations
DBMATE_RUN = DBMATE_STRICT=true $(DBMATE_CMD) --no-dump-schema

dev:
	uv run --env-file .env uvicorn practice.main:app --reload

migrate:
	$(DBMATE_RUN) migrate

migration-new: export MIGRATION_NAME = $(NAME)
migration-new:
	@test -n "$${MIGRATION_NAME}" || { echo 'Usage: make migration-new NAME=add_column'; exit 2; }
	$(DBMATE_CMD) new "$${MIGRATION_NAME}"

migration-status:
	$(DBMATE_RUN) status

migration-rollback:
	$(DBMATE_RUN) rollback

seed-dev:
	uv run --env-file .env sh -ec '\
		: "$${DATABASE_URL:?Set DATABASE_URL in .env}"; \
		: "$${DEV_USER_PASSWORD_HASH:?Set DEV_USER_PASSWORD_HASH in .env}"; \
		: "$${DEV_ADMIN_PASSWORD_HASH:?Set DEV_ADMIN_PASSWORD_HASH in .env}"; \
		exec psql -X --dbname "$$DATABASE_URL" -v ON_ERROR_STOP=1 -f scripts/seed_dev_users.sql'
