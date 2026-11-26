# Practice

## Настройки запуска

FastAPI и Alembic получают настройки из переменных окружения. Создай `.env` на основе `.env.example`, укажи параметры PostgreSQL и добавь `JWT__SECRET`, `GOOGLE_OAUTH__CLIENT_ID` и `GOOGLE_OAUTH__CLIENT_SECRET`.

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

При сборке образа `practice` устанавливается в виртуальное окружение контейнера. Передай `.env` при запуске:

```sh
docker build -t practice:local .
docker run --rm --env-file .env -p 127.0.0.1:8000:8000 practice:local
```

Для PostgreSQL на Mac с Docker Desktop добавь `-e PGHOST=host.docker.internal` в команду `docker run` перед именем образа. В обоих вариантах запуска Swagger UI доступен по адресу <http://127.0.0.1:8000/docs>.

### Переменные окружения

| Переменные | Кто читает |
| --- | --- |
| `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` | `asyncpg` при подключении к PostgreSQL из FastAPI или Alembic |
| `JWT__SECRET`, `GOOGLE_OAUTH__CLIENT_ID`, `GOOGLE_OAUTH__CLIENT_SECRET` | `Config()` в `src/practice/config.py` |
| `JWT__ALGORITHM`, `JWT__ACCESS_TOKEN_TTL_SECONDS`, `GOOGLE_OAUTH__REDIRECT_URI` | `Config()` в `src/practice/config.py`, есть значения по умолчанию |

В Kubernetes передавай эти переменные через ConfigMap и Secret. Миграционной Job нужны только параметры подключения к PostgreSQL. Для FastAPI в кластере задай `GOOGLE_OAUTH__REDIRECT_URI` с публичным адресом приложения.
