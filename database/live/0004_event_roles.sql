-- Event-specific roles; never grant access from attendance declarations.
CREATE TABLE live_event_role_records (
 event_id TEXT NOT NULL REFERENCES live_events_records(id) ON DELETE CASCADE,
 profile_id TEXT NOT NULL REFERENCES product_profiles(id) ON DELETE CASCADE,
 role TEXT NOT NULL CHECK(length(trim(role)) BETWEEN 1 AND 80),
 state TEXT NOT NULL CHECK(state IN ('pending','confirmed','revoked')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(event_id,profile_id,role)
);
CREATE INDEX idx_live_event_role_profile ON live_event_role_records(profile_id,event_id,state);
