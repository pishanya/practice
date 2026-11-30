# Practice

## Запуск

Скопируй [`.env.example`](.env.example) в `.env`. Создай пустую базу PostgreSQL и укажи её в `DATABASE_URL`. Для пароля со специальными символами используй URL-кодирование.

Из корня проекта создай пару RSA-ключей по путям из `.env.example`. Один раз сгенерируй пару для каждого окружения.

```sh
(
  umask 077
  mkdir -p .keys
  openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out .keys/jwt-private.pem
  openssl pkey -in .keys/jwt-private.pem -pubout -out .keys/jwt-public.pem
)
```

`JWT__PRIVATE_KEY_PATH` и `JWT__PUBLIC_KEY_PATH` задают пути к PEM-файлам. Сервис аутентификации хранит закрытый ключ, другим сервисам для проверки передаётся открытый. `JWT__ISSUER` задаёт идентификатор издателя, а `JWT__AUDIENCE` — идентификатор этого API.

### Локально

```sh
make migrate
make dev
```

### Docker

Укажи в `DATABASE_URL` адрес PostgreSQL, доступный из контейнеров. Например, на Docker Desktop используй `host.docker.internal` для PostgreSQL на хосте. Перед запуском API примени миграции отдельным контейнером. Контейнер запускается с UID `10001`. Дай этому UID право читать файлы ключей и заходить в каталог `.keys`. Например, на Linux можно выдать эти права через `setfacl -m u:10001:--x .keys` и `setfacl -m u:10001:r-- .keys/jwt-private.pem .keys/jwt-public.pem`.

```sh
docker run --rm --env-file .env -e DBMATE_STRICT=true \
  -v "$PWD/migrations:/migrations:ro" \
  ghcr.io/amacneil/dbmate:2.38.2 --migrations-dir /migrations --no-dump-schema migrate
docker build -t practice:local .
docker run --rm --env-file .env \
  --mount "type=bind,source=$PWD/.keys,target=/run/jwt,readonly" \
  -e JWT__PRIVATE_KEY_PATH=/run/jwt/jwt-private.pem \
  -e JWT__PUBLIC_KEY_PATH=/run/jwt/jwt-public.pem \
  -p 127.0.0.1:8000:8000 practice:local
```

### Миграции

Установи dbmate для локальных команд. Dbmate создаёт таблицу `schema_migrations` и записывает в неё каждую применённую версию. [Установка dbmate](https://github.com/amacneil/dbmate#installation)

| Команда | Действие |
| --- | --- |
| `make migrate` | Применить ожидающие миграции. |
| `make migration-status` | Посмотреть применённые и ожидающие версии. |
| `make migration-new NAME=add_bio_to_profiles` | Создать файл с секциями `migrate:up` и `migrate:down` в `migrations/`. |
| `make migration-rollback` | Выполнить `down` последней применённой миграции. |

### Вход и обновление токенов

Задай `AUTH__ORIGIN` равным origin браузерного приложения, включая схему и порт. Приложение и API работают на одном origin. Для локального запуска используй `http://127.0.0.1:8000`, для развёртывания — свой HTTPS origin. `/login`, `/refresh` и `/logout` проверяют заголовок `Origin`. При вызове из HTTP-клиента укажи его явно и сохраняй cookie между запросами.

`POST /login` и `POST /refresh` возвращают access token с подписью RS256 в JSON для `Authorization: Bearer`. Refresh token передаётся через `HttpOnly` cookie. При повторном входе бэкенд отзывает сессию того же пользователя, найденную по cookie. `POST /logout` отзывает сессию и удаляет cookie. Уже выданные access token действуют до `exp`.

Сессия действует 7 дней с момента входа. Браузер должен выполнять только один запрос `/refresh` за раз, в том числе при нескольких вкладках. Если ответ на `/refresh` потерялся после коммита, повтор с погашенным токеном отзовёт сессию. При `401` от `/refresh` клиенту нужно снова войти.

### Тестовые пользователи

После миграций запусти `make seed-dev` для отдельной локальной базы PostgreSQL. Команда использует `psql` и тот же `DATABASE_URL`, что и приложение.

Добавь в `.env` Argon2-хеши паролей для `test_user` и `test_admin` в `DEV_USER_PASSWORD_HASH` и `DEV_ADMIN_PASSWORD_HASH` соответственно. Хеши из прежнего локального SQL подходят. Чтобы сгенерировать новые, выполни по одному разу для каждого пароля:

```sh
uv run python -c 'from argon2 import PasswordHasher; from getpass import getpass; print(PasswordHasher().hash(getpass()))'
```

Записывай хеши в одинарных кавычках, чтобы сохранить символы `$`. При повторном запуске seed сохраняет существующие учётные записи вместе с их паролями и ролями.
