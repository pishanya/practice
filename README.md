# Practice

Шаблон серверного OIDC-входа для FastAPI. В разработке провайдером служит Keycloak, на препроде проекта «Фактическое использование» — СУДИР. Оба окружения используют Authorization Code, PKCE S256, серверный обмен с `client_secret_basic` и одну схему PostgreSQL.

## Настройки окружения

Скопируй `.env.example` в `.env`. Задай свой `DATABASE_URL`, выданный окружению `OIDC__CLIENT_SECRET` и общий для всех экземпляров приложения `AUTH__ENCRYPTION_KEY`. Ключ для шифрования ID token можно один раз сгенерировать командой `uv run python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'`. Храни ключ и секрет на сервере.

| Переменная | Локальный Keycloak | Препрод СУДИР |
| --- | --- | --- |
| AUTH__ORIGIN | http://127.0.0.1:8000 | https://proverkanedvizhimosti.mos.ru |
| OIDC__DISCOVERY_URL | http://localhost:8080/realms/practice/.well-known/openid-configuration | https://sudir-test.mos.ru/blitz/.well-known/openid-configuration |
| OIDC__ISSUER | http://localhost:8080/realms/practice | https://sudir-test.mos.ru |
| OIDC__CLIENT_ID | practice-api | proverkanedvizhimosti.mos.ru |

Issuer должен точно совпадать со значением из discovery. Приложение получает адреса авторизации, обмена кода, UserInfo, JWKS и завершения SSO из этого документа. Для препрода нужны доверенные сертификаты TLS как у приложения, так и у провайдера.

## Локальный запуск

1. Запусти существующие контейнеры `practice-keycloak` и `practice-postgres`. Используй базу `practice_oidc`.
2. В realm `practice` настрой confidential-клиент `practice-api`. Включи Client authentication, Standard flow и обязательный PKCE S256. Отключи Direct access grants, Implicit flow и Use refresh tokens. Разреши scopes `openid profile email`. Для проверки профиля задай имя и email тестовому пользователю.
3. Зарегистрируй redirect URI `http://127.0.0.1:8000/auth/callback` и post logout redirect URI `http://127.0.0.1:8000/auth/logout/callback`. Отключи Front channel logout. На Docker Desktop для Backchannel logout URL укажи `http://host.docker.internal:8000/auth/backchannel-logout`, включи Backchannel logout session required. Этот адрес открывает сервер Keycloak из контейнера.
4. Установи uv и dbmate. Выполни `uv sync --locked`, `make migrate`, затем `make dev`. Открой [вход](http://127.0.0.1:8000/auth/login). Успешный вход заканчивается на `GET /users/user`. Вторая миграция завершает старые браузерные сессии. Пользователи, роли и профили сохраняются.

## Вход и выход

Браузер получает HttpOnly cookie. Сервер проверяет ID token и получает профиль через UserInfo. В PostgreSQL пользователь определяется по паре `(issuer, sub)`. Имя обновляется при входе, прикладная роль хранится локально. Access token используется только для UserInfo. Email остаётся в ответе провайдера. Сессия действует до `expires_in`, затем API возвращает `401`, а браузер может снова перейти на `GET /auth/login`.

Для выхода отправляй с того же origin HTML-форму. Браузер должен выполнить навигацию через провайдер и вернуться на `GET /auth/logout/callback`.

```html
<form method="post" action="/auth/logout"><button>Выйти</button></form>
```

Локальная сессия закрывается при POST. Возврат от провайдера связан с браузером одноразовым state на пять минут. Серверный выход работает отдельно: провайдер отправляет подписанный logout_token на `POST /auth/backchannel-logout`. При sid завершаются сессии этого входа, при одном sub — сессии пользователя у данного издателя. API проверяет подпись и свежесть уведомления, повторная доставка обработанного jti безопасна.

## Проверка и развёртывание

Для интеграционных тестов задай `TEST_DATABASE_URL` отдельной базы PostgreSQL. Команда `uv run python -m unittest discover -s tests -v` применит миграции в изолированных схемах. Для браузерной приёмки проверь оба направления выхода: возврат на страницу завершения после формы и немедленный отказ API по старой cookie после завершения сессии в консоли провайдера.

На препроде публичные HTTPS-обработчики должны находиться на домене из заявки. Проверь доступ приложения к discovery, JWKS, token endpoint и UserInfo, а также доступ сервера СУДИР к `/auth/backchannel-logout`. В заявке № 5271 этот путь запрошен. Для подтверждения подключения требуется фактическая доставка уведомления по клиенту из карточки № 1295.

Для Docker используй `docker build -t practice:local .`. Перед стартом примени dbmate-миграции в целевой базе, передай контейнеру окружение, опубликуй порт 8000 за HTTPS-прокси. Хосты в DSN и адресах провайдера должны быть доступны из контейнера. В прокси исключи из логов query string OIDC, заголовки Location, Authorization, Cookie и тела обмена токенами.
