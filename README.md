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

### Тестовые пользователи

После миграций запусти `make seed-dev` для отдельной локальной базы PostgreSQL. Команда использует `psql` и настройки `PG*` из окружения и `.env`.

Добавь в `.env` Argon2-хеши паролей для `test_user` и `test_admin` в `DEV_USER_PASSWORD_HASH` и `DEV_ADMIN_PASSWORD_HASH` соответственно. Хеши из прежнего локального SQL подходят. Чтобы сгенерировать новые, выполни по одному разу для каждого пароля:

```sh
uv run python -c 'from argon2 import PasswordHasher; from getpass import getpass; print(PasswordHasher().hash(getpass()))'
```

Записывай хеши в одинарных кавычках, чтобы сохранить символы `$`. При повторном запуске seed сохраняет существующие учётные записи вместе с их паролями и ролями.
