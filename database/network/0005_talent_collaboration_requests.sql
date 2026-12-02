-- Network owns this relationship; it never creates personal Circle membership.
CREATE TABLE net_talent_collaboration_requests (
 id TEXT PRIMARY KEY NOT NULL,
 talent_id TEXT NOT NULL REFERENCES net_profile_talents(id) ON DELETE CASCADE,
 requester_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 owner_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 message TEXT NOT NULL DEFAULT '' CHECK(length(message)<=500),
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','accepted','declined')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 decided_at TEXT,
 UNIQUE(talent_id,requester_id),
 CHECK(requester_id<>owner_id),
 CHECK((status='pending' AND decided_at IS NULL) OR (status<>'pending' AND decided_at IS NOT NULL))
);
CREATE INDEX net_talent_collaboration_owner ON net_talent_collaboration_requests(owner_id,status,created_at);
CREATE INDEX net_talent_collaboration_requester ON net_talent_collaboration_requests(requester_id,created_at);
CREATE TRIGGER net_talent_collaboration_validate BEFORE INSERT ON net_talent_collaboration_requests
WHEN NEW.status<>'pending' OR NOT EXISTS (
 SELECT 1 FROM net_profile_talents WHERE id=NEW.talent_id AND profile_id=NEW.owner_id
)
BEGIN
 SELECT RAISE(ABORT,'invalid talent collaboration request');
END;
CREATE TRIGGER net_talent_collaboration_immutable BEFORE UPDATE ON net_talent_collaboration_requests
WHEN NEW.id<>OLD.id OR NEW.talent_id<>OLD.talent_id OR NEW.owner_id<>OLD.owner_id OR NEW.requester_id<>OLD.requester_id OR NEW.message<>OLD.message OR NEW.created_at<>OLD.created_at OR OLD.status<>'pending' OR NEW.status NOT IN ('accepted','declined')
BEGIN
 SELECT RAISE(ABORT,'invalid talent collaboration transition');
END;
CREATE TRIGGER net_talent_collaboration_requested AFTER INSERT ON net_talent_collaboration_requests
BEGIN
 INSERT INTO net_notifications(id,recipient_id,actor_id,category,event_type,source_id,created_at)
 VALUES('talent-collaboration-request:'||NEW.id,NEW.owner_id,NEW.requester_id,'collaboration','talent_collaboration_requested',NEW.id,NEW.created_at);
END;
CREATE TRIGGER net_talent_collaboration_decided AFTER UPDATE OF status ON net_talent_collaboration_requests
BEGIN
 UPDATE net_notifications SET read_at=COALESCE(read_at,CURRENT_TIMESTAMP) WHERE id='talent-collaboration-request:'||NEW.id;
 INSERT INTO net_notifications(id,recipient_id,actor_id,category,event_type,source_id,created_at)
 VALUES('talent-collaboration-response:'||NEW.id,NEW.requester_id,NEW.owner_id,'collaboration','talent_collaboration_'||NEW.status,NEW.id,NEW.decided_at);
END;
