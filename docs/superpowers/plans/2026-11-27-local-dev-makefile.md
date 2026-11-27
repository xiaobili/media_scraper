# Local Development Makefile Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a root Makefile command that starts the Vue frontend and FastAPI backend concurrently for local development.

**Architecture:** Add phony `backend` and `frontend` targets that run the existing development commands in their respective directories. The `dev` target recursively invokes GNU Make with two jobs so both services run together without custom shell process management.

**Tech Stack:** GNU Make, `uv`, Uvicorn, pnpm, Vite.

**Spec:** [2026-11-27-makefile-design.md](../specs/2026-11-27-makefile-design.md)

## Global Constraints

- Preserve the documented Vite and Uvicorn commands and their default ports.
- Use GNU Make's parallel target execution; add no runtime or package dependencies.
- Keep Docker Compose and production serving unchanged.

## Review Focus

- Running from the repository root must invoke commands from the correct `backend/` and `frontend/` directories; assert with `make --dry-run dev`.
- Individual targets must not accidentally start the other service; assert with `make --dry-run backend` and `make --dry-run frontend`.
- The existing `backend/` and `frontend/` directories must not cause Make to skip recipes; declare service targets phony and verify their dry-run output.
- Missing `uv` or `pnpm` should remain a visible command failure, not a swallowed error; recipes must directly invoke those tools.
- Concurrent service output may interleave; this is acceptable for local development and must not be hidden with output redirection.

---

### Task 1: Add root development Makefile

**Files:**
- Create: `Makefile`

**Interfaces:**
- `make dev`: runs `backend` and `frontend` concurrently via recursive GNU Make with two jobs.
- `make backend`: runs `uv run uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8080` from `backend/`.
- `make frontend`: runs `pnpm dev` from `frontend/`.

- [x] **Step 1: Verify the combined target is absent**

Run: `make --dry-run dev`
Expected: fails because the repository does not yet define a `dev` target.

- [x] **Step 2: Add `Makefile`**

Declare `dev`, `backend`, and `frontend` as `.PHONY`. Make `dev` run `$(MAKE) --no-print-directory --jobs=2 backend frontend`. The individual recipes must use the exact commands in the Interfaces section and `cd` to their corresponding directories.

- [x] **Step 3: Verify the combined and individual commands**

Run: `make --dry-run dev && make --dry-run backend && make --dry-run frontend`
Expected: the combined output includes both service commands in their respective directories, and each individual target prints only its own command.
