# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM node:22-slim AS frontend-build

WORKDIR /frontend
COPY frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml ./
RUN corepack enable \
    && pnpm install --frozen-lockfile

COPY frontend/ ./
RUN pnpm build


FROM debian:trixie-slim AS sqlite-build

ARG SQLITE_VERSION=3540000
ARG SQLITE_SHA256=134ec0802dda5795816e25d25872d20b312cb3973438c49b30bc40b7705ea9ed

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build
RUN curl -fsSLo sqlite.tar.gz \
        "https://www.sqlite.org/2026/sqlite-autoconf-${SQLITE_VERSION}.tar.gz" \
    && echo "${SQLITE_SHA256}  sqlite.tar.gz" | sha256sum -c - \
    && tar xzf sqlite.tar.gz \
    && cd "sqlite-autoconf-${SQLITE_VERSION}" \
    && ./configure --prefix=/opt/sqlite --disable-static \
    && make -j"$(nproc)" \
    && make install


FROM python:3.14.10-slim AS runtime

COPY --from=sqlite-build /opt/sqlite /opt/sqlite
ENV LD_LIBRARY_PATH=/opt/sqlite/lib \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    MS_DATA_DIR=/data \
    MS_HOST=0.0.0.0 \
    MS_PORT=8080 \
    UV_CACHE_DIR=/tmp/uv-cache

COPY --from=ghcr.io/astral-sh/uv:0.12.23 /uv /uvx /bin/

RUN useradd --create-home --uid 1000 app \
    && mkdir -p /data \
    && chown app:app /data

WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev

COPY backend/app ./app
COPY backend/alembic.ini ./
COPY backend/migrations ./migrations
COPY backend/entrypoint.sh /entrypoint.sh
COPY --from=frontend-build /frontend/dist ./static
RUN chown -R app:app /app \
    && chmod 0755 /entrypoint.sh \
    && setpriv --version >/dev/null

VOLUME ["/data"]
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=3)"

ENTRYPOINT ["/entrypoint.sh"]
CMD ["/app/.venv/bin/uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
