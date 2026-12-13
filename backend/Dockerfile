FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.8 /uv /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev

RUN useradd --create-home --uid 10001 falltrack \
    && mkdir -p /data \
    && chown falltrack:falltrack /data
USER falltrack

ENV FALLTRACK_ENVIRONMENT=production \
    FALLTRACK_HOST=0.0.0.0 \
    FALLTRACK_DATA_DIR=/data \
    FALLTRACK_FRONTEND_DIST=/nonexistent \
    FALLTRACK_CORS_ORIGINS='["http://127.0.0.1:8080"]'

EXPOSE 8000
CMD ["/app/.venv/bin/uvicorn", "falltrack.api.app_factory:create_app", "--factory", \
     "--host", "0.0.0.0", "--port", "8000"]
