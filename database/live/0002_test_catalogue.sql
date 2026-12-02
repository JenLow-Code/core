-- Persistent test catalogue; never grants publication approval or event ownership.
-- Test records are separate from approved public events.
CREATE TABLE live_events_test_records (
 id TEXT PRIMARY KEY NOT NULL,
 slug TEXT NOT NULL UNIQUE CHECK(slug LIKE 'test-%' AND slug NOT GLOB '*[^a-z0-9-]*' AND length(slug) BETWEEN 6 AND 100),
 title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 200),
 short_invitation TEXT,
 starts_at TEXT NOT NULL CHECK(strftime('%Y-%m-%dT%H:%M:%SZ',starts_at) IS NOT NULL AND starts_at=strftime('%Y-%m-%dT%H:%M:%SZ',starts_at)),
 ends_at TEXT NOT NULL CHECK(strftime('%Y-%m-%dT%H:%M:%SZ',ends_at) IS NOT NULL AND ends_at=strftime('%Y-%m-%dT%H:%M:%SZ',ends_at) AND ends_at>starts_at),
 timezone TEXT NOT NULL,
 venue_name TEXT NOT NULL,
 venue_address TEXT NOT NULL DEFAULT '',
 is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_live_events_test_upcoming ON live_events_test_records(is_active,ends_at,starts_at,id);
