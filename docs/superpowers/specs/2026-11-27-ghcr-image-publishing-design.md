# Full-Stack GHCR Image

## Intent

Build and publish one self-contained image for self-hosted installs. The image
must serve both the Vue frontend and FastAPI backend from the existing
single-origin application.

## Goals

- Build the frontend and backend into one runtime image.
- Build the frontend with the version and lockfile already declared by the
  frontend project, then copy `frontend/dist` into `/app/static`.
- Keep Docker Compose and GitHub Actions on the same repository-root build
  context and Dockerfile.
- Publish multi-platform `linux/amd64` and `linux/arm64` images to
  `ghcr.io/<owner>/<repository>`.
- On `master`, publish `latest` and a commit SHA tag. On `v*` tags, publish the
  matching Git tag. Support manual publication.
- Build pull requests without publishing.
- Document the published image and trigger/tag behavior for operators.

## Non-goals and constraints

- Keep the existing single-container, same-origin API and SPA deployment.
- Do not add a separate frontend container or deployment proxy.
- Do not change API behavior or deploy the image.
- Do not change GHCR package visibility; leave it to GitHub package settings.
- Use the repository-provided `GITHUB_TOKEN`, with package write permission
  limited to publishing runs.
- The frontend requires Node `>=22.12` and uses pnpm `12.15.0`.
- The backend already serves an existing `index.html` from `/app/static` with
  SPA fallback; its Docker image currently omits those build artifacts.
- Exclude local databases, secrets, dependencies, and test/build caches from
  the repository-root Docker build context.

## Approaches

- **Multi-stage build in the existing backend Dockerfile (chosen):** build
  `frontend/dist` in a Node stage and copy it into the Python runtime image.
  Compose and the publishing workflow share the repository-root context.
- **Build the frontend as a separate CI artifact:** adds artifact handoff and
  leaves local Compose needing a separate build process, risking different
  images.
- **Split frontend and backend into separate containers:** changes the
  established single-origin deployment and does not meet the one-image goal.

## Design

Add a Node frontend build stage to `backend/Dockerfile` using Node 22,
Corepack/pnpm, and the frozen lockfile. Copy its `dist` output to `/app/static`
in the existing Python runtime stage. Change Compose and both workflow builds
to use the repository root as the context, and add a root `.dockerignore` so
local data and secrets are not sent to the builder.

Keep the GHCR workflow's build-only PR job and its existing release triggers,
tags, platforms, and job-level package permissions. Update Docker
documentation to state that the image contains both frontend and backend, and
retain the private-package authentication guidance. Package access remains
governed by GitHub settings.

## Remaining implementation choices

Keep the current maintained action versions and configure the Node build stage
so architecture-independent frontend assets are built on the builder platform
for efficient multi-platform image builds.
