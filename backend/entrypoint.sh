#!/bin/sh
# Container entrypoint: adopt /data, assert the SQLite build, apply migrations,
# then drop from root to PUID:PGID and exec the container command.
set -eu

PUID="${PUID:-1000}"
PGID="${PGID:-1000}"
MS_DATA_DIR="${MS_DATA_DIR:-/data}"

log() {
    printf 'media-scraper: %s\n' "$*" >&2
}

die() {
    log "$*"
    exit 1
}

case "$PUID" in
    *[!0-9]*) die "PUID must be a positive integer (got '$PUID')" ;;
esac
case "$PGID" in
    *[!0-9]*) die "PGID must be a positive integer (got '$PGID')" ;;
esac
[ "$PUID" -gt 0 ] || die "PUID must be greater than 0 (got '$PUID')"
[ "$PGID" -gt 0 ] || die "PGID must be greater than 0 (got '$PGID')"

if [ "$(id -u)" -eq 0 ]; then
    mkdir -p "$MS_DATA_DIR"
    chown -R "$PUID:$PGID" "$MS_DATA_DIR"
    log "starting as ${PUID}:${PGID} (data: ${MS_DATA_DIR})"
    exec setpriv \
        --reuid "$PUID" \
        --regid "$PGID" \
        --clear-groups \
        --no-new-privs \
        -- "$0" "$@"
fi

if [ "$(id -u)" -ne "$PUID" ] || [ "$(id -g)" -ne "$PGID" ]; then
    die "running as $(id -u):$(id -g), but PUID:PGID is ${PUID}:${PGID}; start the container as root (do not set compose 'user:') or match the ids"
fi

if [ -z "${HOME:-}" ] || [ ! -w "$HOME" ]; then
    HOME=/tmp
    export HOME
fi

mkdir -p "$MS_DATA_DIR"

.venv/bin/python - <<'PY'
import sqlite3
import sys

minimum = (3, 51, 3)
version = tuple(int(part) for part in sqlite3.sqlite_version.split(".")[:3])
if version < minimum:
    sys.exit(
        f"media-scraper: SQLite {sqlite3.sqlite_version} is too old; "
        ">= 3.51.3 is required to avoid the WAL reset corruption bug"
    )
PY

log "applying database migrations"
.venv/bin/alembic upgrade head

[ "$#" -gt 0 ] || die "no command supplied"
exec "$@"
