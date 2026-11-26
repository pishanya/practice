# Practice

## Запуск

Скопируй [`.env.example`](.env.example) в `.env`, проверь настройки PostgreSQL и добавь `JWT__SECRET`, `GOOGLE_OAUTH__CLIENT_ID` и `GOOGLE_OAUTH__CLIENT_SECRET`.

### Локально

```sh
uv run --env-file .env uvicorn practice.main:app
```

### Docker

```sh
docker build -t practice:local .
docker run --rm --env-file .env -p 127.0.0.1:8000:8000 practice:local
```

### Миграции

```sh
uv run --env-file .env alembic upgrade head
```
