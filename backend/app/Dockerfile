FROM python:3.12-slim AS build

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /build
RUN python -m venv /opt/venv

COPY requirements.lock ./
RUN pip install --no-deps --require-hashes --only-binary :all: -r requirements.lock

COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-deps . \
    && pip uninstall --yes pip

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    STORAGE_DIR=/data/storage \
    OPENAPI_SPEC_PATH=/app/openapi.yaml

WORKDIR /app

COPY --from=build /opt/venv /opt/venv
COPY --from=contract openapi.yaml ./openapi.yaml
RUN useradd --create-home --uid 10001 evidea \
    && mkdir -p /data/storage \
    && chown evidea:evidea /data/storage

USER evidea

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/live', timeout=4).status == 200 else 1)"]

CMD ["uvicorn", "evidea.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
