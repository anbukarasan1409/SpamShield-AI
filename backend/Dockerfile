# syntax=docker/dockerfile:1
# Build from the repository root, because the image also needs the legacy detection code (ADR-0002):
#   docker build -f backend/Dockerfile .

FROM python:3.13-slim AS build
RUN pip install --no-cache-dir uv==0.11.32
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY backend/src src
RUN uv sync --locked --no-dev

FROM python:3.13-slim
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin spamshield \
    && install --directory --owner=spamshield /models
COPY --from=build /app/backend /app/backend
COPY backend/alembic.ini /app/backend/
COPY backend/migrations /app/backend/migrations
COPY config.py /app/
COPY database /app/database
COPY ml_engine /app/ml_engine
WORKDIR /app/backend
ENV PATH=/app/backend/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    SPAMSHIELD_HOST=0.0.0.0 \
    SPAMSHIELD_MODEL_PATH=/models/spamshield_model.joblib
USER spamshield
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/system/health', timeout=4)"]
CMD ["python", "-m", "spamshield"]
