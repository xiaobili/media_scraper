# Full-Stack GHCR Image Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build one Docker image containing the Media Scraper frontend and backend, and publish it to GHCR.

**Architecture:** Add a Node/pnpm frontend build stage to the existing backend Dockerfile, then copy `frontend/dist` into the backend runtime image at `/app/static`. Docker Compose and GitHub Actions will use the repository root as the build context so both source trees are available.

**Tech Stack:** Docker multi-stage builds, Node 22, pnpm 12.15.0, Python 3.14, GitHub Actions, Docker Buildx, GHCR.

**Spec:** `docs/superpowers/specs/2026-11-27-ghcr-image-publishing-design.md`

## Global Constraints

- The frontend requires Node `>=22.12` and uses pnpm `12.15.0`.
- Build the frontend with its frozen lockfile and copy `frontend/dist` to `/app/static`.
- Docker Compose and both GitHub workflow jobs use repository-root context and `backend/Dockerfile`.
- Publish `linux/amd64` and `linux/arm64`.
- Publish on `master`, `v*` tags, and manual dispatch; do not publish on pull requests.
- On `master`, publish `latest` and a long commit SHA tag; on `v*` tags, publish the matching Git tag; manual dispatch publishes the selected commit SHA tag (and `latest` on `master`).
- Do not change GHCR package visibility; limit `packages: write` to the publishing job.
- The root Docker context must exclude local databases, secrets, dependency directories, and build/test caches.

## Review Focus

- The runtime image must contain both `static/index.html` and `static/assets/`; verify by building and inspecting the resulting image.
- No local database, secret key, `.env`, or dependency cache may enter the root build context; review `.dockerignore` patterns.
- The frontend build must use the declared Node/pnpm versions and frozen lockfile; verify `pnpm build` succeeds in the Docker stage.
- Compose and both workflow builds must use the same root context and backend Dockerfile; inspect their resolved configuration.
- PRs must remain build-only while release triggers, tags, multi-platform output, and GHCR permissions remain unchanged; run actionlint and inspect workflow conditions.

---

### Task 1: Build and publish a single full-stack image

**Files:**
- Create: `.dockerignore`
- Modify: `backend/Dockerfile`
- Modify: `docker-compose.yml`
- Modify: `.github/workflows/publish-image.yml`
- Modify: `backend/README.md`

**Interfaces:**
- Consumes: `frontend/package.json`, `frontend/pnpm-lock.yaml`, `frontend/pnpm-workspace.yaml`, `backend/app/main.py`'s existing default static path, and the existing Docker release triggers.
- Produces: a runtime image with the built SPA at `/app/static` and the existing API server, built consistently by Compose and GH Actions.

- [x] **Step 1: Reproduce the missing frontend in the current image**

  Run:

  ```bash
  docker build -t media-scraper:frontend-check -f backend/Dockerfile backend
  docker run --rm --entrypoint sh media-scraper:frontend-check -c 'test -s /app/static/index.html'
  ```

  Expected: the build succeeds and the image check fails because the existing backend-only image has no `/app/static/index.html`.

- [x] **Step 2: Add the locked frontend build stage and safe repository-root context**

  In `backend/Dockerfile`, build the architecture-independent frontend in a `--platform=$BUILDPLATFORM` Node 22 stage using Corepack, pnpm 12.15.0, and `pnpm install --frozen-lockfile`; run `pnpm build` and copy `/frontend/dist` to `/app/static` in the Python runtime stage. Update backend `COPY` sources for the repository-root context. Create root `.dockerignore` rules excluding local state, credentials, dependencies, and test/build output.

- [x] **Step 3: Point Compose and both workflow jobs at the shared build context**

  Change Compose to `context: .` and `dockerfile: backend/Dockerfile`. Change the PR and publishing Buildx steps to `context: .` and `file: backend/Dockerfile`. Preserve existing GHCR events, tags, platforms, permissions, and PR `push: false`.

- [x] **Step 4: Document the full-stack image**

  Update the backend Docker documentation to state that the image contains the Vue frontend and FastAPI backend, served together by the existing backend static-file fallback. Keep the existing GHCR image reference, tag rules, and private-package login guidance accurate.

- [x] **Step 5: Verify the built image and project checks**

  Run:

  ```bash
  docker buildx build --platform linux/amd64 --load -t media-scraper:fullstack-check -f backend/Dockerfile .
  docker run --rm --entrypoint sh media-scraper:fullstack-check -c 'test -s /app/static/index.html && test -d /app/static/assets'
  docker compose config --quiet
  docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint:latest .github/workflows/publish-image.yml
  (cd backend && uv run --no-sync pytest -q)
  (cd frontend && pnpm test)
  ```

  Expected: all commands exit 0; the image contains the built SPA, Compose resolves, actionlint reports no diagnostics, and backend/frontend tests pass.
