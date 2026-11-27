# Makefile Design: Local Development

## Intent

Provide one root-level command to start the Vue frontend and FastAPI backend
together for local development, while retaining the existing hot-reload
behavior and allowing either service to be started independently.

## Goals and constraints

- `make dev` starts the frontend and backend concurrently.
- Preserve the documented Vite and Uvicorn commands and their default ports.
- Use GNU Make's parallel target execution; add no runtime or package
  dependencies.
- Keep Docker Compose and production serving unchanged.

## Approaches

- **GNU Make parallel targets (selected):** compose the existing frontend and
  backend targets with parallel Make execution. This is small and avoids
  custom process management.
- **Shell process supervisor:** launch both processes in one recipe and add
  signal handling/cleanup. This is more explicit but adds shell-specific
  lifecycle logic.
- **Docker Compose:** add the frontend to the container workflow. This changes
  the development model and does not directly provide the requested local
  hot-reload workflow.

## Implementation calls

Add a root `Makefile` with a combined `dev` target plus individual frontend
and backend targets. Use the existing `pnpm dev` and `uv run uvicorn` commands.
The user selected local development and GNU Make parallel targets. No setup,
build, production, or Docker behavior is in scope.
