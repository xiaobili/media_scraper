-- 媒体库整理与刮削工具 · SQLite schema (v1)
-- Target: SQLite >= 3.51.3 (WAL reset fix). All tables are STRICT.
-- Runtime PRAGMAs are set by the application on every connection:
--   PRAGMA foreign_keys = ON;
--   PRAGMA journal_mode = WAL;
--   PRAGMA synchronous = NORMAL;
--   PRAGMA busy_timeout = 5000;
-- Timestamps are UTC epoch milliseconds (INTEGER).
-- Calendar dates (air/premiere dates) are ISO `YYYY-MM-DD` TEXT.

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------------
-- Identity
-- ---------------------------------------------------------------------------

CREATE TABLE users (
    id                     INTEGER PRIMARY KEY,
    username               TEXT    NOT NULL UNIQUE,
    password_hash          TEXT    NOT NULL,
    password_changed_at_ms INTEGER NOT NULL,
    last_login_at_ms       INTEGER,
    created_at_ms          INTEGER NOT NULL,
    updated_at_ms          INTEGER NOT NULL
) STRICT;

CREATE TABLE sessions (
    id             TEXT    PRIMARY KEY,              -- random 256-bit, base64url
    user_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf_token     TEXT    NOT NULL,
    user_agent     TEXT,
    client_ip      TEXT,
    created_at_ms  INTEGER NOT NULL,
    last_seen_at_ms INTEGER NOT NULL,
    expires_at_ms  INTEGER NOT NULL,
    revoked_at_ms  INTEGER
) STRICT;

CREATE INDEX idx_sessions_user ON sessions(user_id, expires_at_ms);
CREATE INDEX idx_sessions_expiry ON sessions(expires_at_ms);

-- ---------------------------------------------------------------------------
-- Media sources and libraries
-- ---------------------------------------------------------------------------

CREATE TABLE source_endpoints (
    id                 INTEGER PRIMARY KEY,
    name               TEXT    NOT NULL UNIQUE,
    type               TEXT    NOT NULL CHECK (type IN ('local', 'openlist')),
    base_path          TEXT,                          -- local: allowed base directory
    base_url           TEXT,                          -- openlist: e.g. http://nas:5244
    auth_mode          TEXT    CHECK (auth_mode IN ('token', 'password')),
    username           TEXT,
    credentials_enc    BLOB,                          -- AES-GCM envelope (JSON plaintext)
    capabilities_json  TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(capabilities_json)),
    writable           INTEGER NOT NULL DEFAULT 0 CHECK (writable IN (0, 1)),
    last_checked_at_ms INTEGER,
    last_error         TEXT,
    created_at_ms      INTEGER NOT NULL,
    updated_at_ms      INTEGER NOT NULL,
    row_version        INTEGER NOT NULL DEFAULT 0,
    strm_base_url      TEXT,
    strm_url_template  TEXT,
    CHECK (
        (type = 'local'    AND base_path IS NOT NULL AND base_url IS NULL)
        OR
        (type = 'openlist' AND base_url IS NOT NULL AND base_path IS NULL)
    ),
    CHECK (type = 'openlist' OR auth_mode IS NULL),
    CHECK (type <> 'openlist' OR auth_mode IS NOT NULL),
    CHECK (base_path IS NULL OR base_path LIKE '/%'),
    CHECK (base_url IS NULL OR lower(base_url) LIKE 'http://%' OR lower(base_url) LIKE 'https://%')
) STRICT;

CREATE TABLE libraries (
    id                     INTEGER PRIMARY KEY,
    name                   TEXT    NOT NULL,
    endpoint_id            INTEGER NOT NULL REFERENCES source_endpoints(id) ON DELETE RESTRICT,
    root_path              TEXT    NOT NULL,
    root_path_key          TEXT    NOT NULL,
    media_type             TEXT    NOT NULL CHECK (media_type IN ('tv', 'anime', 'movie')),
    default_provider       TEXT    CHECK (default_provider IN ('tmdb', 'bangumi')),
    provider_fallback_json TEXT    NOT NULL DEFAULT '[]' CHECK (json_valid(provider_fallback_json)),
    language               TEXT    NOT NULL DEFAULT 'zh-CN',
    exclusions_json        TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(exclusions_json)),
    templates_json         TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(templates_json)),
    scan_schedule          TEXT    CHECK (scan_schedule IS NULL OR length(scan_schedule) > 0),
    auto_execute           INTEGER NOT NULL DEFAULT 0 CHECK (auto_execute IN (0, 1)),
    writable               INTEGER NOT NULL DEFAULT 0 CHECK (writable IN (0, 1)),
    last_scan_at_ms        INTEGER,
    created_at_ms          INTEGER NOT NULL,
    updated_at_ms          INTEGER NOT NULL,
    row_version            INTEGER NOT NULL DEFAULT 0,
    execution_concurrency  INTEGER NOT NULL DEFAULT 4
                           CHECK (execution_concurrency BETWEEN 1 AND 16),
    write_options_json     TEXT    NOT NULL DEFAULT '{}'
                           CHECK (json_valid(write_options_json)),
    strm_json              TEXT    NOT NULL DEFAULT '{}'
                           CHECK (json_valid(strm_json)),
    UNIQUE (endpoint_id, root_path_key),
    CHECK (root_path LIKE '/%')
) STRICT;

CREATE INDEX idx_libraries_endpoint ON libraries(endpoint_id);

-- ---------------------------------------------------------------------------
-- Series / seasons / episodes (scraped catalogue)
-- ---------------------------------------------------------------------------

CREATE TABLE series (
    id                      INTEGER PRIMARY KEY,
    library_id              INTEGER NOT NULL REFERENCES libraries(id) ON DELETE RESTRICT,
    folder_path             TEXT    NOT NULL,         -- directory for series-level artifacts
    folder_path_key         TEXT    NOT NULL,
    parsed_title            TEXT    NOT NULL,
    parsed_title_key        TEXT    NOT NULL,
    parsed_year             INTEGER CHECK (parsed_year IS NULL OR parsed_year BETWEEN 1800 AND 2200),
    parse_confidence        REAL    CHECK (parse_confidence IS NULL OR (parse_confidence >= 0 AND parse_confidence <= 1)),
    media_type              TEXT    NOT NULL CHECK (media_type IN ('tv', 'anime', 'movie')),
    provider                TEXT    CHECK (provider IN ('tmdb', 'bangumi')),
    provider_subject_id     TEXT,
    match_state             TEXT    NOT NULL DEFAULT 'unmatched'
                                    CHECK (match_state IN ('unmatched', 'low_confidence', 'matched', 'locked', 'ignored')),
    confidence              REAL    CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    title                   TEXT,
    original_title          TEXT,
    overview                TEXT,
    premiered_date          TEXT    CHECK (premiered_date IS NULL OR premiered_date GLOB '????-??-??'),
    status                  TEXT,
    rating                  REAL    CHECK (rating IS NULL OR (rating >= 0 AND rating <= 10)),
    votes                   INTEGER CHECK (votes IS NULL OR votes >= 0),
    genres_json             TEXT    NOT NULL DEFAULT '[]' CHECK (json_valid(genres_json)),
    studios_json            TEXT    NOT NULL DEFAULT '[]' CHECK (json_valid(studios_json)),
    actors_json              TEXT    NOT NULL DEFAULT '[]' CHECK (json_valid(actors_json)),
    external_ids_json       TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(external_ids_json)),
    poster_url              TEXT,
    fanart_url              TEXT,
    total_seasons           INTEGER CHECK (total_seasons IS NULL OR total_seasons >= 0),
    total_episodes          INTEGER CHECK (total_episodes IS NULL OR total_episodes >= 0),
    metadata_snapshot_json  TEXT    CHECK (metadata_snapshot_json IS NULL OR json_valid(metadata_snapshot_json)),
    last_scraped_at_ms      INTEGER,
    created_at_ms           INTEGER NOT NULL,
    updated_at_ms           INTEGER NOT NULL,
    row_version             INTEGER NOT NULL DEFAULT 0,
    UNIQUE (library_id, folder_path_key, parsed_title_key),
    CHECK (match_state NOT IN ('matched', 'locked')
           OR (provider IS NOT NULL AND provider_subject_id IS NOT NULL)),
    CHECK (match_state <> 'locked' OR confidence = 1.0)
) STRICT;

CREATE INDEX idx_series_library_match ON series(library_id, match_state);
CREATE INDEX idx_series_library_title ON series(library_id, parsed_title_key);
CREATE INDEX idx_series_provider ON series(provider, provider_subject_id);

CREATE TABLE seasons (
    id                  INTEGER PRIMARY KEY,
    series_id           INTEGER NOT NULL REFERENCES series(id) ON DELETE CASCADE,
    season_number       INTEGER NOT NULL CHECK (season_number >= 0),
    provider_season_id  TEXT,
    name                TEXT,
    overview            TEXT,
    air_date            TEXT CHECK (air_date IS NULL OR air_date GLOB '????-??-??'),
    poster_url          TEXT,
    episode_count       INTEGER CHECK (episode_count IS NULL OR episode_count >= 0),
    created_at_ms       INTEGER NOT NULL,
    updated_at_ms       INTEGER NOT NULL,
    UNIQUE (series_id, season_number)
) STRICT;

CREATE TABLE episodes (
    id                  INTEGER PRIMARY KEY,
    season_id           INTEGER NOT NULL REFERENCES seasons(id) ON DELETE CASCADE,
    episode_number      INTEGER NOT NULL CHECK (episode_number >= 0),
    provider_episode_id TEXT,
    title               TEXT,
    overview            TEXT,
    air_date            TEXT CHECK (air_date IS NULL OR air_date GLOB '????-??-??'),
    runtime_minutes     INTEGER CHECK (runtime_minutes IS NULL OR runtime_minutes >= 0),
    still_url           TEXT,
    rating              REAL CHECK (rating IS NULL OR (rating >= 0 AND rating <= 10)),
    created_at_ms       INTEGER NOT NULL,
    updated_at_ms       INTEGER NOT NULL,
    UNIQUE (season_id, episode_number)
) STRICT;

CREATE INDEX idx_episodes_season ON episodes(season_id, episode_number);

-- ---------------------------------------------------------------------------
-- Plans / tasks / operations
-- ---------------------------------------------------------------------------

CREATE TABLE plans (
    id                INTEGER PRIMARY KEY,
    library_id        INTEGER NOT NULL REFERENCES libraries(id) ON DELETE RESTRICT,
    kind              TEXT    NOT NULL DEFAULT 'apply' CHECK (kind IN ('apply', 'undo', 'strm')),
    mode              TEXT    NOT NULL CHECK (mode IN ('rename_in_place', 'archive', 'local_mirror', 'openlist_mirror')),
    status            TEXT    NOT NULL DEFAULT 'draft'
                              CHECK (status IN ('draft', 'confirmed', 'executing', 'completed',
                                                'partial', 'failed', 'canceled',
                                                'undoing', 'undone', 'partially_undone')),
    undo_of_plan_id   INTEGER REFERENCES plans(id) ON DELETE RESTRICT,
    summary_json      TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(summary_json)),
    created_at_ms     INTEGER NOT NULL,
    confirmed_at_ms   INTEGER,
    executed_at_ms    INTEGER,
    undone_at_ms      INTEGER,
    updated_at_ms     INTEGER NOT NULL,
    row_version       INTEGER NOT NULL DEFAULT 0,
    CHECK (kind <> 'undo' OR undo_of_plan_id IS NOT NULL),
    CHECK (undo_of_plan_id IS NULL OR undo_of_plan_id <> id)
) STRICT;

CREATE INDEX idx_plans_library_created ON plans(library_id, created_at_ms DESC);
CREATE INDEX idx_plans_status ON plans(status, created_at_ms DESC);

CREATE TABLE tasks (
    id                 INTEGER PRIMARY KEY,
    type               TEXT    NOT NULL CHECK (type IN ('scan', 'match', 'scrape', 'plan',
                                                        'execute', 'undo', 'cleanup')),
    library_id         INTEGER REFERENCES libraries(id) ON DELETE SET NULL,
    plan_id            INTEGER REFERENCES plans(id) ON DELETE SET NULL,
    retry_of_task_id   INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
    status             TEXT    NOT NULL DEFAULT 'pending'
                               CHECK (status IN ('pending', 'running', 'succeeded', 'partial',
                                                 'failed', 'canceled', 'interrupted')),
    progress           REAL    NOT NULL DEFAULT 0 CHECK (progress >= 0 AND progress <= 1),
    counts_json        TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(counts_json)),
    params_json        TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(params_json)),
    result_json        TEXT    CHECK (result_json IS NULL OR json_valid(result_json)),
    error_code         TEXT,
    error_message      TEXT,
    lease_owner        TEXT,
    lease_expires_at_ms INTEGER,
    heartbeat_at_ms    INTEGER,
    cancel_requested   INTEGER NOT NULL DEFAULT 0 CHECK (cancel_requested IN (0, 1)),
    started_at_ms      INTEGER,
    finished_at_ms     INTEGER,
    created_at_ms      INTEGER NOT NULL,
    updated_at_ms      INTEGER NOT NULL,
    row_version        INTEGER NOT NULL DEFAULT 0,
    CHECK (status <> 'running' OR lease_owner IS NOT NULL)
) STRICT;

CREATE INDEX idx_tasks_claim ON tasks(status, lease_expires_at_ms, created_at_ms);
CREATE INDEX idx_tasks_library_created ON tasks(library_id, created_at_ms DESC);
CREATE INDEX idx_tasks_plan ON tasks(plan_id, created_at_ms DESC);

CREATE TABLE task_logs (
    id            INTEGER PRIMARY KEY,
    task_id       INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    level         TEXT    NOT NULL CHECK (level IN ('info', 'warning', 'error')),
    message       TEXT    NOT NULL,
    detail_json   TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(detail_json)),
    created_at_ms INTEGER NOT NULL
) STRICT;

CREATE INDEX idx_task_logs_task ON task_logs(task_id, id);

CREATE TABLE media_files (
    id                INTEGER PRIMARY KEY,
    library_id        INTEGER NOT NULL REFERENCES libraries(id) ON DELETE RESTRICT,
    endpoint_id       INTEGER NOT NULL REFERENCES source_endpoints(id) ON DELETE RESTRICT,
    series_id         INTEGER REFERENCES series(id) ON DELETE SET NULL,
    path              TEXT    NOT NULL,
    path_key          TEXT    NOT NULL,
    parent_path       TEXT    NOT NULL,
    name              TEXT    NOT NULL,
    ext               TEXT    NOT NULL,
    size_bytes        INTEGER NOT NULL CHECK (size_bytes >= 0),
    mtime_ms          INTEGER NOT NULL,
    season_number     INTEGER CHECK (season_number IS NULL OR season_number >= 0),
    episode_start     INTEGER CHECK (episode_start IS NULL OR episode_start >= 0),
    episode_end       INTEGER CHECK (episode_end IS NULL OR episode_end >= 0),
    episode_title_hint TEXT,
    quality           TEXT,
    source_tag        TEXT,
    video_codec       TEXT,
    audio_codec       TEXT,
    release_group     TEXT,
    subtitle_language TEXT,
    version           INTEGER CHECK (version IS NULL OR version >= 1),
    parse_state       TEXT    NOT NULL DEFAULT 'pending'
                              CHECK (parse_state IN ('pending', 'parsed', 'unrecognized', 'manual')),
    parse_confidence  REAL    CHECK (parse_confidence IS NULL OR (parse_confidence >= 0 AND parse_confidence <= 1)),
    index_state       TEXT    NOT NULL DEFAULT 'active'
                              CHECK (index_state IN ('active', 'missing', 'removed')),
    last_scan_task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
    created_at_ms     INTEGER NOT NULL,
    updated_at_ms     INTEGER NOT NULL,
    row_version       INTEGER NOT NULL DEFAULT 0,
    UNIQUE (endpoint_id, path_key),
    CHECK (path LIKE '/%'),
    CHECK (parent_path LIKE '/%'),
    CHECK (episode_end IS NULL OR episode_start IS NOT NULL),
    CHECK (episode_end IS NULL OR episode_start IS NULL OR episode_end >= episode_start),
    CHECK (parse_state NOT IN ('parsed', 'manual') OR series_id IS NOT NULL)
) STRICT;

CREATE INDEX idx_media_files_library_state ON media_files(library_id, parse_state, index_state);
CREATE INDEX idx_media_files_series ON media_files(series_id, index_state);
CREATE INDEX idx_media_files_library_series ON media_files(library_id, series_id);

CREATE TABLE plan_items (
    id                   INTEGER PRIMARY KEY,
    plan_id              INTEGER NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
    media_file_id        INTEGER NOT NULL REFERENCES media_files(id) ON DELETE RESTRICT,
    action               TEXT    NOT NULL CHECK (action IN ('rename', 'archive', 'undo', 'strm')),
    src_path             TEXT,
    dst_path             TEXT,
    sidecar_json         TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(sidecar_json)),
    expected_size_bytes  INTEGER CHECK (expected_size_bytes IS NULL OR expected_size_bytes >= 0),
    expected_mtime_ms    INTEGER,
    status               TEXT    NOT NULL DEFAULT 'pending'
                                 CHECK (status IN ('pending', 'skipped', 'succeeded', 'failed', 'undone')),
    error_message        TEXT,
    created_at_ms        INTEGER NOT NULL,
    updated_at_ms        INTEGER NOT NULL,
    UNIQUE (plan_id, media_file_id)
) STRICT;

CREATE INDEX idx_plan_items_plan_status ON plan_items(plan_id, status);
CREATE INDEX idx_plan_items_media ON plan_items(media_file_id);

CREATE TABLE plan_series_sidecars (
    id             INTEGER PRIMARY KEY,
    plan_id        INTEGER NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
    series_id      INTEGER NOT NULL REFERENCES series(id) ON DELETE RESTRICT,
    series_title   TEXT    NOT NULL,
    folder_path    TEXT    NOT NULL,
    kind           TEXT    NOT NULL CHECK (kind IN ('series_nfo', 'poster', 'fanart', 'season_poster')),
    dst_path       TEXT    NOT NULL,
    url            TEXT,
    season         INTEGER CHECK (season IS NULL OR season >= 0),
    status         TEXT    NOT NULL DEFAULT 'pending'
                           CHECK (status IN ('pending', 'succeeded', 'skipped', 'failed')),
    error_message  TEXT,
    created_at_ms  INTEGER NOT NULL,
    updated_at_ms  INTEGER NOT NULL,
    UNIQUE (plan_id, dst_path)
) STRICT;

CREATE INDEX idx_plan_series_sidecars_plan ON plan_series_sidecars(plan_id, id);

CREATE TABLE strm_artifacts (
    id              INTEGER PRIMARY KEY,
    library_id      INTEGER NOT NULL REFERENCES libraries(id) ON DELETE CASCADE,
    endpoint_id     INTEGER NOT NULL REFERENCES source_endpoints(id) ON DELETE CASCADE,
    series_id       INTEGER REFERENCES series(id) ON DELETE SET NULL,
    kind            TEXT    NOT NULL CHECK (kind IN ('strm','episode_nfo','series_nfo',
                                                      'poster','fanart','season_poster','thumb')),
    source_path     TEXT,
    dst_path        TEXT    NOT NULL,
    dst_path_key    TEXT    NOT NULL,
    content_sha256  TEXT,
    content_text    TEXT,
    source_url      TEXT,
    size_bytes      INTEGER CHECK (size_bytes IS NULL OR size_bytes >= 0),
    mtime_ms        INTEGER,
    state           TEXT    NOT NULL DEFAULT 'active'
                            CHECK (state IN ('active','unregistered','deleted')),
    created_at_ms   INTEGER NOT NULL,
    updated_at_ms   INTEGER NOT NULL,
    UNIQUE (library_id, dst_path_key)
) STRICT;
CREATE INDEX idx_strm_artifacts_library_kind ON strm_artifacts(library_id, kind);
CREATE INDEX idx_strm_artifacts_source ON strm_artifacts(source_path);

CREATE TABLE operations (
    id             INTEGER PRIMARY KEY,
    plan_id        INTEGER NOT NULL REFERENCES plans(id) ON DELETE RESTRICT,
    plan_item_id   INTEGER NOT NULL REFERENCES plan_items(id) ON DELETE RESTRICT,
    endpoint_id    INTEGER NOT NULL REFERENCES source_endpoints(id) ON DELETE RESTRICT,
    seq            INTEGER NOT NULL CHECK (seq > 0),
    op_type        TEXT    NOT NULL CHECK (op_type IN ('mkdir', 'rename', 'move', 'upload',
                                                       'delete', 'rmdir')),
    src_path       TEXT,
    dst_path       TEXT,
    size_bytes     INTEGER CHECK (size_bytes IS NULL OR size_bytes >= 0),
    mtime_ms       INTEGER,
    created_object INTEGER NOT NULL DEFAULT 0 CHECK (created_object IN (0, 1)),
    status         TEXT    NOT NULL CHECK (status IN ('succeeded', 'failed')),
    error_message  TEXT,
    created_at_ms  INTEGER NOT NULL,
    UNIQUE (plan_item_id, seq)
) STRICT;

CREATE INDEX idx_operations_plan ON operations(plan_id, seq);
CREATE INDEX idx_operations_item ON operations(plan_item_id, seq);

-- ---------------------------------------------------------------------------
-- Provider cache / settings / audit
-- ---------------------------------------------------------------------------

CREATE TABLE provider_cache (
    provider          TEXT NOT NULL CHECK (provider IN ('tmdb', 'bangumi')),
    cache_key         TEXT NOT NULL,
    language          TEXT NOT NULL,
    payload_json      TEXT NOT NULL CHECK (json_valid(payload_json)),
    http_etag         TEXT,
    http_last_modified TEXT,
    fetched_at_ms     INTEGER NOT NULL,
    expires_at_ms     INTEGER NOT NULL,
    PRIMARY KEY (provider, cache_key, language)
) STRICT;

CREATE INDEX idx_provider_cache_expiry ON provider_cache(expires_at_ms);

CREATE TABLE settings (
    key           TEXT PRIMARY KEY,
    value_json    TEXT NOT NULL CHECK (json_valid(value_json)),
    encrypted     INTEGER NOT NULL DEFAULT 0 CHECK (encrypted IN (0, 1)),
    updated_at_ms INTEGER NOT NULL
) STRICT;

CREATE TABLE audit_events (
    id            INTEGER PRIMARY KEY,
    actor_type    TEXT NOT NULL CHECK (actor_type IN ('admin', 'system')),
    actor_id      INTEGER,
    event_type    TEXT NOT NULL,
    target_type   TEXT,
    target_id     INTEGER,
    detail_json   TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(detail_json)),
    created_at_ms INTEGER NOT NULL
) STRICT;

CREATE INDEX idx_audit_created ON audit_events(created_at_ms DESC);
CREATE INDEX idx_audit_event ON audit_events(event_type, created_at_ms DESC);

-- ---------------------------------------------------------------------------
-- Read models
-- ---------------------------------------------------------------------------

CREATE VIEW v_library_stats AS
SELECT
    l.id AS library_id,
    (SELECT COUNT(*) FROM series s WHERE s.library_id = l.id) AS series_count,
    (SELECT COUNT(*) FROM media_files mf
      WHERE mf.library_id = l.id AND mf.index_state = 'active') AS media_file_count,
    (SELECT COUNT(*) FROM media_files mf
      WHERE mf.library_id = l.id AND mf.index_state = 'active'
        AND mf.parse_state = 'unrecognized') AS unrecognized_count,
    (SELECT COUNT(*) FROM series s
      WHERE s.library_id = l.id AND s.match_state IN ('unmatched', 'low_confidence')) AS review_count,
    (SELECT COUNT(*) FROM media_files mf
      WHERE mf.library_id = l.id AND mf.index_state = 'missing') AS missing_count
FROM libraries l;
