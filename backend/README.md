# Media Scraper Backend

## Local development

```bash
cd backend
uv sync
uv run uvicorn app.main:create_app --factory --reload --host 0.0.0.0 --port 8080
```

- OpenAPI: <http://127.0.0.1:8080/api/docs>
- Health: <http://127.0.0.1:8080/healthz>
- First run: `POST /api/v1/setup` with `{"username": "...", "password": "..."}`.

Tests and checks:

```bash
uv run pytest
uv run ruff check .
uv run mypy app
```

### Live OpenList contract tests

`tests/contract/test_openlist_live.py` is skipped by default. Point it at a
real OpenList instance to verify auth, recursive listing, stat, mkdir, upload,
rename, move, overwrite and delete end to end:

```bash
MS_OPENLIST_LIVE_URL=http://127.0.0.1:5244 \
MS_OPENLIST_LIVE_TOKEN=... \
MS_OPENLIST_LIVE_READ_PATH=/some/bounded/dir \
MS_OPENLIST_LIVE_WRITE_PATH=/some/disposable/dir \
uv run pytest tests/contract/test_openlist_live.py
```

`MS_OPENLIST_LIVE_USERNAME` / `MS_OPENLIST_LIVE_PASSWORD` can be used instead of
a token. The read path is walked recursively but stops after 50 files. The write
test creates a unique `ms-live-<uuid>` directory under the write path and
removes it, so point that variable only at disposable storage.

## Docker

```bash
mkdir -p data
PUID="$(id -u)" PGID="$(id -g)" docker compose up --build
```

The image compiles SQLite 3.54.0 and verifies the tarball checksum. The app
refuses to start if the runtime SQLite is older than 3.51.3 (WAL reset fix).
The same Dockerfile builds the Vue frontend with its locked pnpm dependencies
and serves it from `/`; Compose and GHCR use the same repository-root context.

### Published image

GitHub Actions publishes the image to
`ghcr.io/<owner>/<repository>` for `linux/amd64` and `linux/arm64`. Replace
`<owner>/<repository>` with the lowercase owner and repository name on GitHub.
The image includes the Vue frontend and FastAPI backend in one container; the
backend serves the frontend from `/` and the API from `/api`.
Pushes to `master` publish `latest` and a `sha-<commit>` tag; `v*` Git tags
publish the matching image tag. Pull requests build both architectures without
publishing, and manual workflow runs publish the selected commit's SHA tag
(`latest` is also updated when run on `master`).

For private packages, authenticate to GHCR before pulling:

```bash
OWNER=your-github-owner
REPOSITORY=your-repository
docker login ghcr.io
docker pull "ghcr.io/${OWNER}/${REPOSITORY}:latest"
```

Package visibility is controlled by the package's GitHub settings.

The container starts as root only long enough for `/entrypoint.sh` to
`chown -R` the data volume to `PUID:PGID`, assert the SQLite version, and run
`alembic upgrade head`; it then drops privileges with `setpriv` and execs
Uvicorn. Pass `PUID`/`PGID` as environment variables (compose does this) and do
not set `user:` on the service — a non-root container cannot fix `/data`
ownership.

## Database migrations

Alembic owns the schema lifecycle. `Database.initialize()` runs
`alembic upgrade head` during application startup, and adopts databases that
were created before Alembic by stamping them at the current head.

```bash
uv run alembic upgrade head   # apply migrations (also runs on startup)
uv run alembic current        # show the applied revision
```

`app/adapters/db/schema.sql` is the executable baseline and must stay identical
to the migration chain; `tests/integration/test_migrations.py` fails on drift.
New schema changes therefore need both an updated `schema.sql` and a follow-up
migration.

## Notes

- Only one Uvicorn worker may run; the task runner and SQLite writer are
  designed for a single process.
- `MS_APP_SECRET` (base64url, 32 bytes) is optional; without it a
  `secret.key` is generated under `MS_DATA_DIR`.
- If `secret.key` is missing but the database still holds encrypted
  credentials, startup fails instead of generating a new key. Restore the
  original key or set `MS_APP_SECRET`; this prevents silently undecryptable
  credentials.
- `MS_STATIC_DIR` points at a built frontend directory (default
  `backend/static`). When `<dir>/index.html` exists, the backend serves
  `/assets/*` and falls back to `index.html` for non-API routes.
- Runtime settings: `GET/PATCH /api/v1/settings` manages TMDB / Bangumi
  credentials, base URLs, language, User-Agent and proxy. Secrets are
  AES-GCM encrypted, never returned, and provider clients are rebuilt
  immediately after a change. Environment variables remain the defaults.
- Auth: `GET /api/v1/auth/status` is public and reports `setup_required`,
  `auth_disabled` and `version`. `POST /api/v1/auth/password` changes the
  admin password and revokes other sessions.
- New API surface added for the frontend contract:
  - `GET /api/v1/libraries` returns `stats`, `effective_writable` and
    `read_only_reason`; preflight updates referencing libraries.
  - `GET /api/v1/series/{id}/files` lists indexed media files.
  - `POST/DELETE /api/v1/series/{id}/ignore` toggles the ignored match state.
  - `GET /api/v1/plans` lists plans across libraries with pagination;
    plan items include `series_id` / `series_title`.
  - `POST /api/v1/plans/{id}/retry-failed` retries only failed items.
  - `GET /api/v1/tasks/{id}/logs` returns lifecycle logs (`after_id`,
    `limit` max 500).
  - `POST /api/v1/libraries/{id}/templates/preview` and
    `/exclusions/preview` validate configuration without writing.
- STRM mirror generation (OpenList source libraries only):
  - `GET/PUT/DELETE /api/v1/libraries/{id}/strm` reads, replaces or clears
    the mirror config (`mode`, `endpoint_id`, `root_path`, `write_options`).
    `keep_old_artifacts=true` is required when changing the target while
    registered artifacts exist; otherwise generate a cleanup plan first.
  - `POST /api/v1/libraries/{id}/strm-plans` generates a STRM plan
    (optional `series_ids`); `POST /api/v1/libraries/{id}/strm/cleanup-plans`
    generates a delete-only plan for the current mirror.
  - `POST /api/v1/sources/{id}/strm-test` (`{"path": "/media/tv/..."}`)
    builds the configured play URL and probes it with `HEAD` (falling back
    to a ranged `GET`).
  - OpenList source endpoints accept `strm_base_url` and
    `strm_url_template` via `PATCH /api/v1/sources/{id}`. The default
    template is `{base}/d/{path}`. The media server must be able to read
    the `/d/` URL anonymously or as a guest; otherwise `.strm` files will
    not play.
- OpenList and TMDB/Bangumi credentials can be entered through the API/UI
  (`/api/v1/sources` and `/api/v1/settings`).
