.PHONY: dev migrate migration-new migration-status migration-rollback

DBMATE ?= dbmate
DBMATE_CMD = $(DBMATE) --migrations-dir ./migrations
DBMATE_RUN = DBMATE_STRICT=true $(DBMATE_CMD) --no-dump-schema

dev:
	uv run --env-file .env uvicorn --no-access-log practice.main:app --reload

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
