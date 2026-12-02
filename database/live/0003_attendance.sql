-- Voluntary declarations. The bearer capability is hashed server-side; email is not retained while delivery is unavailable.
CREATE TABLE live_attendance_records (
 id TEXT PRIMARY KEY NOT NULL,
 event_id TEXT REFERENCES live_events_records(id) ON DELETE CASCADE,
 test_event_id TEXT REFERENCES live_events_test_records(id) ON DELETE CASCADE,
 email_fingerprint TEXT NOT NULL,
 capability_hash TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('declared','withdrawn')),
 mail_state TEXT NOT NULL DEFAULT 'blocked' CHECK(mail_state IN ('blocked','queued','sent','failed')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK((event_id IS NOT NULL)+(test_event_id IS NOT NULL)=1)
);
CREATE UNIQUE INDEX idx_live_attendance_event_email ON live_attendance_records(event_id,email_fingerprint) WHERE event_id IS NOT NULL;
CREATE UNIQUE INDEX idx_live_attendance_test_email ON live_attendance_records(test_event_id,email_fingerprint) WHERE test_event_id IS NOT NULL;
CREATE UNIQUE INDEX idx_live_attendance_event_cap ON live_attendance_records(event_id,capability_hash) WHERE event_id IS NOT NULL;
CREATE UNIQUE INDEX idx_live_attendance_test_cap ON live_attendance_records(test_event_id,capability_hash) WHERE test_event_id IS NOT NULL;
CREATE INDEX idx_live_attendance_event_state ON live_attendance_records(event_id,state);
CREATE INDEX idx_live_attendance_test_state ON live_attendance_records(test_event_id,state);
CREATE TABLE live_attendance_rate_records (
 bucket TEXT PRIMARY KEY NOT NULL,
 hits INTEGER NOT NULL,
 expires_at INTEGER NOT NULL
);
