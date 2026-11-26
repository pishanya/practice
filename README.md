# Practice

## Запуск

Создай `.env` на основе [`.env.example`](.env.example) и заполни обязательные [переменные окружения](#переменные-окружения).

### Локально

Из корня репозитория выполни команду запуска. `uv` установит зависимости и подключит исходники `src/practice` к виртуальному окружению в редактируемом режиме.

```sh
uv run --env-file .env uvicorn practice.main:app
```

Команда для применения миграций:

```sh
uv run --env-file .env alembic upgrade head
```

### Docker

```sh
docker build -t practice:local .
docker run --rm --env-file .env -p 127.0.0.1:8000:8000 practice:local
```

Для PostgreSQL на Mac с Docker Desktop добавь `-e PGHOST=host.docker.internal` в команду `docker run` перед именем образа. В обоих вариантах запуска Swagger UI доступен по адресу <http://127.0.0.1:8000/docs>.

### Переменные окружения

| Переменные | Назначение |
| --- | --- |
| `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` | Подключение FastAPI и Alembic к PostgreSQL |
| `JWT__SECRET`, `GOOGLE_OAUTH__CLIENT_ID`, `GOOGLE_OAUTH__CLIENT_SECRET` | Обязательные настройки FastAPI, добавь их в `.env` |
| `JWT__ALGORITHM`, `JWT__ACCESS_TOKEN_TTL_SECONDS`, `GOOGLE_OAUTH__REDIRECT_URI` | Настройки FastAPI со значениями по умолчанию |

В Kubernetes передавай эти переменные через ConfigMap и Secret. Миграционной Job нужны только параметры подключения к PostgreSQL. Для FastAPI в кластере задай `GOOGLE_OAUTH__REDIRECT_URI` с публичным адресом приложения.
