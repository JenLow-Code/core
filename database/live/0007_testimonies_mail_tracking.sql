-- Provider identifier is private; sent means accepted by provider, not delivered.
ALTER TABLE live_attendance_records ADD COLUMN provider_message_id TEXT;
CREATE TABLE live_testimony_records (
 id TEXT PRIMARY KEY NOT NULL,
 event_id TEXT NOT NULL REFERENCES live_events_records(id) ON DELETE CASCADE,
 capability_hash TEXT NOT NULL,
 author_name TEXT NOT NULL DEFAULT '' CHECK(length(author_name)<=120),
 testimony TEXT NOT NULL CHECK(length(trim(testimony)) BETWEEN 1 AND 4000),
 publication_consent INTEGER NOT NULL DEFAULT 0 CHECK(publication_consent IN (0,1)),
 review_state TEXT NOT NULL DEFAULT 'pending' CHECK(review_state IN ('pending','selected','rejected')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(event_id,capability_hash),
 CHECK(review_state<>'selected' OR publication_consent=1)
);
CREATE INDEX idx_live_testimony_event ON live_testimony_records(event_id,review_state);
