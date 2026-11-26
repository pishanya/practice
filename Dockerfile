FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.10.8 /uv /usr/local/bin/uv

WORKDIR /app

ENV UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH"

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY README.md ./
COPY src/ ./src/
RUN uv sync --locked --no-dev --no-editable

COPY alembic.ini ./
COPY migrations/ ./migrations/

USER 10001
EXPOSE 8000
CMD ["uvicorn", "practice.main:app", "--host", "0.0.0.0", "--port", "8000"]
