# Practice

## Настройки запуска

FastAPI и Alembic получают настройки из переменных окружения. Локально их загружает `uv` из `.env`.

```sh
uv run --env-file .env uvicorn --app-dir src practice.main:app
uv run --env-file .env alembic upgrade head
```

| Переменные | Кто читает |
| --- | --- |
| `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` | `asyncpg` при подключении к PostgreSQL из FastAPI или Alembic |
| `JWT__SECRET`, `GOOGLE_OAUTH__CLIENT_ID`, `GOOGLE_OAUTH__CLIENT_SECRET` | `Config()` в `src/practice/config.py` |
| `JWT__ALGORITHM`, `JWT__ACCESS_TOKEN_TTL_SECONDS`, `GOOGLE_OAUTH__REDIRECT_URI` | `Config()` в `src/practice/config.py`, есть значения по умолчанию |

В Kubernetes передавай эти переменные через ConfigMap и Secret. Миграционной Job нужны только параметры подключения к PostgreSQL. Для FastAPI в кластере задай `GOOGLE_OAUTH__REDIRECT_URI` с публичным адресом приложения.
