-- Network native push delivery. Apply only after backup, isolated validation and approval.
-- Existing notifications/messages remain the authoritative event records; no backfill.
CREATE TABLE net_push_devices (
 token TEXT PRIMARY KEY NOT NULL CHECK(length(token) BETWEEN 20 AND 220),
 profile_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 session_id TEXT NOT NULL REFERENCES provider_sessions(id) ON DELETE CASCADE,
 registered_at INTEGER NOT NULL DEFAULT (unixepoch())
);
CREATE INDEX net_push_devices_profile ON net_push_devices(profile_id);
CREATE INDEX net_push_devices_session ON net_push_devices(session_id);

CREATE TABLE net_push_outbox (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 token TEXT NOT NULL REFERENCES net_push_devices(token) ON DELETE CASCADE,
 recipient_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 kind TEXT NOT NULL CHECK(kind IN ('notification','message')),
 event_id TEXT NOT NULL,
 created_at INTEGER NOT NULL DEFAULT (unixepoch()),
 next_attempt_at INTEGER NOT NULL DEFAULT (unixepoch()),
 attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts>=0),
 phase TEXT NOT NULL DEFAULT 'pending' CHECK(phase IN ('pending','ticket','done','failed')),
 ticket_id TEXT,
 UNIQUE(token,kind,event_id),
 CHECK(phase<>'ticket' OR ticket_id IS NOT NULL)
);
CREATE INDEX net_push_due ON net_push_outbox(phase,next_attempt_at,id);

-- A token moved to another authenticated session must never inherit earlier jobs.
CREATE TRIGGER net_push_device_reassigned AFTER UPDATE OF profile_id,session_id ON net_push_devices
WHEN NEW.profile_id<>OLD.profile_id OR NEW.session_id<>OLD.session_id
BEGIN
 DELETE FROM net_push_outbox WHERE token=NEW.token;
 DELETE FROM net_push_devices WHERE session_id=NEW.session_id AND token<>NEW.token;
END;
CREATE TRIGGER net_push_device_rotated AFTER INSERT ON net_push_devices
BEGIN
 DELETE FROM net_push_devices WHERE session_id=NEW.session_id AND token<>NEW.token;
END;

-- The existing message event supplies the push for talent recommendations too.
CREATE TRIGGER net_push_notification_enqueued AFTER INSERT ON net_notifications
WHEN NEW.read_at IS NULL AND NEW.event_type<>'talent_recommended'
BEGIN
 INSERT INTO net_push_outbox(token,recipient_id,kind,event_id)
 SELECT d.token,NEW.recipient_id,'notification',NEW.id FROM net_push_devices d
 WHERE d.profile_id=NEW.recipient_id
 AND NOT EXISTS(SELECT 1 FROM net_notification_preferences p WHERE p.profile_id=NEW.recipient_id
   AND p.category=NEW.category AND p.alerts_enabled=0);
END;

CREATE TRIGGER net_push_message_enqueued AFTER INSERT ON net_messages
BEGIN
 INSERT INTO net_push_outbox(token,recipient_id,kind,event_id)
 SELECT d.token,m.profile_id,'message',NEW.id
 FROM net_conversation_members m JOIN net_push_devices d ON d.profile_id=m.profile_id
 JOIN net_conversations v ON v.id=m.conversation_id
 JOIN net_contacts c ON c.id=v.contact_id AND c.status='accepted'
 WHERE m.conversation_id=NEW.conversation_id AND m.profile_id<>NEW.sender_id;
END;
