# GHCR Image Publishing Workflow Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish the existing Media Scraper Docker image to GHCR from GitHub Actions.

**Architecture:** Add one dedicated workflow for PR build validation and publishing events, using the existing backend Dockerfile and multi-platform Buildx builds. Update backend Docker documentation with the image reference and release behavior.

**Tech Stack:** GitHub Actions, Docker Buildx, GHCR.

**Spec:** `docs/superpowers/specs/2026-11-27-ghcr-image-publishing-design.md`

## Global Constraints

- Build from `backend/Dockerfile` with `backend/` as context.
- Publish `linux/amd64` and `linux/arm64`.
- Publish on `master`, `v*` tags, and manual dispatch; do not publish on pull requests.
- On `master`, publish `latest` and a commit SHA tag; on `v*` tags, publish the matching Git tag; manual dispatch publishes a commit SHA tag (and `latest` when run against `master`).
- Do not change GHCR package visibility.
- Limit `packages: write` permission to publishing runs.

## Review Focus

- A pull request must not log in to GHCR or push an image; verify its job has no registry login and `push: false`.
- Only the requested branch/tag/manual events should publish; inspect the `on` filters and publish-job condition.
- Both architectures must be included in the published manifest; verify Buildx receives `linux/amd64,linux/arm64`.
- The package must retain GitHub-managed visibility; verify no workflow step changes package settings.
- The image path must be the repository-derived lowercase `ghcr.io` name; verify metadata uses the GHCR registry and repository name.

---

### Task 1: Publish the application image through GHCR

**Files:**
- Create: `.github/workflows/publish-image.yml`
- Modify: `backend/README.md`

**Interfaces:**
- Consumes: `backend/Dockerfile` and the `backend/` Docker build context already used by `docker-compose.yml`.
- Produces: `ghcr.io/<owner>/<repository>` images tagged `latest` and commit SHA on `master`, the matching `v*` tag on version-tag pushes, and the commit SHA on manual dispatch.

- [ ] **Step 1: Add workflow events and isolated job permissions**

  Configure `push` for branch `master` and tags `v*`, `pull_request`, and `workflow_dispatch`. Set workflow permissions to `contents: read`. Add a PR build job without `packages: write`; add a publishing job limited to non-PR events with `packages: write`.

- [ ] **Step 2: Configure image metadata and multi-platform builds**

  Use maintained Docker setup, metadata, login, and build-push actions. Set up QEMU and Buildx for `linux/amd64` and `linux/arm64`. Derive the GHCR image name from `github.repository`; ensure the metadata action normalizes it to lowercase. Emit `latest` for `master`, a long commit SHA tag for each publishing run, and the source `v*` tag for version-tag pushes. Use GitHub Actions cache.

- [ ] **Step 3: Keep PR validation build-only**

  Build the same context and Dockerfile in the PR job with `push: false`; do not log in to GHCR in that job. Keep both publishing and PR builds on the same platform list.

- [ ] **Step 4: Document image use**

  Update the Docker section in `backend/README.md` with the GHCR image reference, trigger/tag behavior, and a note that private packages require `docker login ghcr.io` before pulling.

- [ ] **Step 5: Validate the workflow and documentation**

  Run `actionlint .github/workflows/publish-image.yml` and check that it reports no errors. Review the workflow against every Review Focus item and verify the README's image and tag guidance matches the workflow.
