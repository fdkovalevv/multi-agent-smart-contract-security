# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /service
COPY pyproject.toml .
RUN --mount=type=cache,target=/root/.cache/pip python -c 'import tomllib; print(*tomllib.load(open("pyproject.toml", "rb"))["project"]["dependencies"], sep="\n")' > /tmp/requirements.txt \
    && pip install -r /tmp/requirements.txt
RUN useradd --create-home --uid 10001 api

FROM base AS service
COPY models models/
COPY app app/
COPY migrations migrations/
COPY alembic.ini .
USER api
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]

FROM base AS tests
RUN --mount=type=cache,target=/root/.cache/pip python -c 'import tomllib; print(*tomllib.load(open("pyproject.toml", "rb"))["project"]["optional-dependencies"]["dev"], sep="\n")' > /tmp/dev.txt \
    && pip install -r /tmp/dev.txt
COPY --from=service /service /service
COPY tests tests/
COPY scripts scripts/
USER api
ENV MYPY_CACHE_DIR=/tmp/mypy RUFF_CACHE_DIR=/tmp/ruff
CMD ["sh", "-c", "alembic upgrade head && alembic check && ruff check . && ruff format --check . && mypy && pytest -q -o cache_dir=/tmp/pytest"]

FROM service AS runtime
