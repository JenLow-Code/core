-- Network-only preferences and event feed. Existing relationships remain authoritative.
CREATE TABLE net_profile_preferences (
 profile_id TEXT PRIMARY KEY NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 shortcut_left TEXT NOT NULL DEFAULT 'fire' CHECK(shortcut_left IN ('fire','messages','notifications','bible','prayers','settings')),
 shortcut_right TEXT NOT NULL DEFAULT 'messages' CHECK(shortcut_right IN ('fire','messages','notifications','bible','prayers','settings')),
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK(shortcut_left<>shortcut_right)
);
CREATE TABLE net_notification_preferences (
 profile_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 category TEXT NOT NULL CHECK(category IN ('contacts','talents','agenda','collaboration','aspirations','system')),
 alerts_enabled INTEGER NOT NULL DEFAULT 1 CHECK(alerts_enabled IN (0,1)),
 PRIMARY KEY(profile_id,category)
);
CREATE TABLE net_notifications (
 id TEXT PRIMARY KEY NOT NULL,
 recipient_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 actor_id TEXT REFERENCES net_identity_profiles(id) ON DELETE SET NULL,
 category TEXT NOT NULL CHECK(category IN ('contacts','talents','agenda','collaboration','aspirations','system')),
 event_type TEXT NOT NULL,
 source_id TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 read_at TEXT,
 UNIQUE(recipient_id,event_type,source_id)
);
CREATE INDEX net_notifications_feed ON net_notifications(recipient_id,created_at DESC,id);
-- Contact events are created atomically with the relationship mutation.
CREATE TRIGGER net_contact_notification_requested AFTER INSERT ON net_contacts
WHEN NEW.status='pending'
BEGIN
 INSERT INTO net_notifications(id,recipient_id,actor_id,category,event_type,source_id,created_at)
 VALUES('contact-request:'||NEW.id,CASE WHEN NEW.requested_by=NEW.profile_a THEN NEW.profile_b ELSE NEW.profile_a END,NEW.requested_by,'contacts','contact_requested',NEW.id,NEW.created_at);
END;
CREATE TRIGGER net_contact_notification_decided AFTER UPDATE OF status ON net_contacts
WHEN OLD.status='pending' AND NEW.status IN ('accepted','declined')
BEGIN
 UPDATE net_notifications SET read_at=COALESCE(read_at,CURRENT_TIMESTAMP) WHERE id='contact-request:'||NEW.id;
 INSERT INTO net_notifications(id,recipient_id,actor_id,category,event_type,source_id,created_at)
 VALUES('contact-response:'||NEW.id,NEW.requested_by,CASE WHEN NEW.requested_by=NEW.profile_a THEN NEW.profile_b ELSE NEW.profile_a END,'contacts','contact_'||NEW.status,NEW.id,NEW.updated_at);
END;
-- Backfill real recorded contact events; no invented events.
INSERT INTO net_notifications(id,recipient_id,actor_id,category,event_type,source_id,created_at,read_at)
 SELECT 'contact-request:'||id,CASE WHEN requested_by=profile_a THEN profile_b ELSE profile_a END,requested_by,'contacts','contact_requested',id,created_at,CASE WHEN status='pending' THEN NULL ELSE updated_at END FROM net_contacts;
INSERT INTO net_notifications(id,recipient_id,actor_id,category,event_type,source_id,created_at,read_at)
 SELECT 'contact-response:'||id,requested_by,CASE WHEN requested_by=profile_a THEN profile_b ELSE profile_a END,'contacts','contact_'||status,id,updated_at,updated_at FROM net_contacts WHERE status IN ('accepted','declined');
