# GHCR Image Publishing Workflow

## Intent

Build the application's Docker image in GitHub Actions and publish it to GitHub
Container Registry (GHCR), making releases available for self-hosted installs.

## Goals

- Build the existing image from `backend/Dockerfile` with `backend/` as context.
- Publish multi-platform `linux/amd64` and `linux/arm64` images to
  `ghcr.io/<owner>/<repository>`.
- On `master`, publish `latest` and a commit SHA tag. On `v*` tags, publish the
  matching Git tag. Support manual publication.
- Build pull requests without publishing.
- Document the published image and trigger/tag behavior for operators.

## Non-goals and constraints

- Do not change Dockerfile or Compose behavior, deploy the image, or add a
  separate frontend image.
- Do not change GHCR package visibility; leave it to GitHub package settings.
- Use the repository-provided `GITHUB_TOKEN`, with package write permission
  limited to publishing runs.

## Approaches

- **Dedicated GHCR workflow (chosen):** explicitly handles build-only PRs and
  publishing events, multi-platform output, and release tags. This matches the
  single existing image and selected registry.
- **Reuse Compose:** couples publishing tags and multi-platform output to the
  development Compose configuration.
- **Reusable generic workflow:** adds abstraction without a second image or
  repository that needs it.

## Design

Add a dedicated workflow under `.github/workflows/` using Buildx. It will use
the current Compose build target, use GitHub Actions cache, and grant
`packages: write` only to the publishing job. PR builds will not log in to
GHCR or push. Branch and version-tag pushes, plus manual dispatch, will publish
to the repository-derived lowercase GHCR image name. A manual run publishes a
commit-SHA tag; package access remains governed by GitHub settings.

Update the backend Docker documentation with the image reference, tag rules,
and note that private packages require registry authentication when pulled.

## Remaining implementation choices

Choose maintained action versions and configure tag metadata, Buildx/QEMU, and
cache details following the repository's existing conventions (none are
present).
