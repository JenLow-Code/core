-- Network aspiration consent and social events. No private workspace membership is
-- granted by an accepted resource invitation. Owner-only editing remains unchanged.
CREATE TABLE net_aspiration_need_invitations (
 id TEXT PRIMARY KEY NOT NULL,
 aspiration_id TEXT NOT NULL REFERENCES net_aspiration_workspaces(id) ON DELETE CASCADE,
 need_id TEXT NOT NULL CHECK(length(need_id) BETWEEN 1 AND 120),
 owner_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 member_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 requested_by TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 last_actor_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 need_title TEXT NOT NULL CHECK(length(need_title) BETWEEN 1 AND 200),
 need_category TEXT NOT NULL CHECK(need_category IN ('person','practical')),
 message TEXT NOT NULL DEFAULT '' CHECK(length(message)<=500),
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','accepted','declined','removed')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK(owner_id<>member_id),
 CHECK(requested_by IN (owner_id,member_id)),
 CHECK(last_actor_id IN (owner_id,member_id))
);
CREATE UNIQUE INDEX net_aspiration_need_active_invite
 ON net_aspiration_need_invitations(aspiration_id,need_id,member_id)
 WHERE status IN ('pending','accepted');
CREATE INDEX net_aspiration_need_member ON net_aspiration_need_invitations(member_id,status);
CREATE INDEX net_aspiration_need_owner ON net_aspiration_need_invitations(aspiration_id,need_id,status);

CREATE TRIGGER net_aspiration_need_invite_guard BEFORE INSERT ON net_aspiration_need_invitations
WHEN NEW.status<>'pending' OR NEW.last_actor_id<>NEW.requested_by OR NOT EXISTS (
 SELECT 1 FROM net_aspiration_workspaces w, json_each(w.document,'$.resources') r
 WHERE w.id=NEW.aspiration_id AND w.owner_profile_id=NEW.owner_id
 AND json_extract(w.document,'$.phase') IN ('Initiation','Croissance')
 AND NOT (COALESCE(json_extract(w.document,'$.paused'),0)=1
   AND COALESCE(json_extract(w.document,'$.pauseUntil'),'')>=date('now'))
 AND json_extract(r.value,'$.id')=NEW.need_id
 AND json_extract(r.value,'$.category')=NEW.need_category
 AND json_extract(r.value,'$.title')=NEW.need_title
)
BEGIN SELECT RAISE(ABORT,'invalid_aspiration_need_invitation'); END;

CREATE TRIGGER net_aspiration_need_invite_transition BEFORE UPDATE ON net_aspiration_need_invitations
WHEN NEW.id<>OLD.id OR NEW.aspiration_id<>OLD.aspiration_id OR NEW.need_id<>OLD.need_id
 OR NEW.owner_id<>OLD.owner_id OR NEW.member_id<>OLD.member_id
 OR NEW.requested_by<>OLD.requested_by OR NEW.need_title<>OLD.need_title
 OR NEW.need_category<>OLD.need_category OR NEW.message<>OLD.message OR NEW.created_at<>OLD.created_at
 OR NOT ((OLD.status='pending' AND NEW.status IN ('accepted','declined') AND NEW.last_actor_id<>OLD.requested_by)
 OR (OLD.status IN ('pending','accepted') AND NEW.status='removed'))
 OR (NEW.status='accepted' AND NOT EXISTS (
 SELECT 1 FROM net_aspiration_workspaces w
 WHERE w.id=NEW.aspiration_id AND json_extract(w.document,'$.phase') IN ('Initiation','Croissance')
 AND NOT (COALESCE(json_extract(w.document,'$.paused'),0)=1
   AND COALESCE(json_extract(w.document,'$.pauseUntil'),'')>=date('now'))))
BEGIN SELECT RAISE(ABORT,'invalid_aspiration_invitation_transition'); END;

-- An active invitation cannot silently be moved to another need or deleted with it.
CREATE TRIGGER net_aspiration_active_need_guard BEFORE UPDATE OF document ON net_aspiration_workspaces
WHEN EXISTS (
 SELECT 1 FROM net_aspiration_need_invitations i
 WHERE i.aspiration_id=OLD.id AND i.status IN ('pending','accepted') AND NOT EXISTS (
 SELECT 1 FROM json_each(NEW.document,'$.resources') r
 WHERE json_extract(r.value,'$.id')=i.need_id AND json_extract(r.value,'$.title')=i.need_title
 AND json_extract(r.value,'$.category')=i.need_category))
BEGIN SELECT RAISE(ABORT,'active_aspiration_need_invitation'); END;

CREATE VIEW net_aspiration_confirmed_people AS
 SELECT i.aspiration_id,i.need_id,i.member_id,n.display_name
 FROM net_aspiration_need_invitations i JOIN net_identity_profiles n ON n.id=i.member_id
 WHERE i.status='accepted' AND i.need_category='person'
 AND i.id=(SELECT j.id FROM net_aspiration_need_invitations j
   WHERE j.aspiration_id=i.aspiration_id AND j.need_id=i.need_id AND j.status='accepted'
   ORDER BY j.updated_at,j.id LIMIT 1);

-- A consent transition updates the workspace and its public projection atomically.
-- The public projection never receives a participant identity or private notes.
CREATE TRIGGER net_aspiration_need_sync AFTER UPDATE OF status ON net_aspiration_need_invitations
WHEN NEW.need_category='person' AND (NEW.status='accepted' OR OLD.status='accepted')
BEGIN
 UPDATE net_aspiration_workspaces SET
 document=json_set(document,
  '$.resources',json((SELECT json_group_array(json(CASE WHEN json_extract(r.value,'$.id')=NEW.need_id
   THEN json_patch(r.value,json_object('confirmed',json(CASE WHEN c.member_id IS NULL THEN 'false' ELSE 'true' END),
    'serverNeedId',CASE WHEN c.member_id IS NOT NULL THEN NEW.need_id END,
    'personId',c.member_id,'acceptedPersonName',c.display_name)) ELSE r.value END))
   FROM json_each(document,'$.resources') r
   LEFT JOIN net_aspiration_confirmed_people c ON c.aspiration_id=NEW.aspiration_id AND c.need_id=NEW.need_id)),
  '$.needs',json((SELECT json_group_array(json_extract(r.value,'$.title'))
   FROM json_each(document,'$.resources') r
   LEFT JOIN net_aspiration_confirmed_people c ON c.aspiration_id=NEW.aspiration_id AND c.need_id=NEW.need_id
   WHERE CASE WHEN json_extract(r.value,'$.id')=NEW.need_id THEN c.member_id IS NULL
     ELSE COALESCE(json_extract(r.value,'$.confirmed'),0)=0 END)),
  '$.foundNeedHistory',json(CASE WHEN NEW.status='accepted' AND NOT EXISTS(
    SELECT 1 FROM json_each(document,'$.foundNeedHistory') h WHERE json_extract(h.value,'$.id')=NEW.need_id)
   THEN json_insert(COALESCE(json_extract(document,'$.foundNeedHistory'),'[]'),'$[#]',
    json_object('id',NEW.need_id,'title',NEW.need_title,'category','person'))
   ELSE COALESCE(json_extract(document,'$.foundNeedHistory'),'[]') END),
  '$.growthEvents',json(CASE WHEN json_extract(document,'$.phase')='Croissance' AND
    COALESCE((SELECT json_extract(r.value,'$.confirmed') FROM json_each(document,'$.resources') r
     WHERE json_extract(r.value,'$.id')=NEW.need_id),0) <>
    EXISTS(SELECT 1 FROM net_aspiration_confirmed_people c WHERE c.aspiration_id=NEW.aspiration_id AND c.need_id=NEW.need_id)
   THEN json_insert(COALESCE(json_extract(document,'$.growthEvents'),'[]'),'$[#]',
    json_object('id',NEW.id||':'||NEW.status,'date',date('now'),
      'kind',CASE WHEN NEW.status='accepted' THEN 'need_found' ELSE 'need_lost' END,
      'needId',NEW.need_id,'title',NEW.need_title,'category','person'))
   ELSE COALESCE(json_extract(document,'$.growthEvents'),'[]') END)),
 public_payload=CASE WHEN public_payload IS NULL THEN NULL ELSE json_set(public_payload,'$.needs',
  json((SELECT json_group_array(json(CASE WHEN p.key=(SELECT r.key FROM json_each(document,'$.resources') r
     WHERE json_extract(r.value,'$.id')=NEW.need_id)
   THEN json_set(p.value,'$.confirmed',json(CASE WHEN EXISTS(
     SELECT 1 FROM net_aspiration_confirmed_people c WHERE c.aspiration_id=NEW.aspiration_id AND c.need_id=NEW.need_id)
     THEN 'true' ELSE 'false' END)) ELSE p.value END))
   FROM json_each(public_payload,'$.needs') p))) END,
 revision=revision+1,updated_at=CURRENT_TIMESTAMP
 WHERE id=NEW.aspiration_id;
END;

CREATE TRIGGER net_aspiration_need_notification_requested AFTER INSERT ON net_aspiration_need_invitations
BEGIN
 INSERT INTO net_notifications(id,recipient_id,actor_id,category,event_type,source_id,created_at)
 VALUES('aspiration-request:'||NEW.id,
 CASE WHEN NEW.requested_by=NEW.owner_id THEN NEW.member_id ELSE NEW.owner_id END,
 NEW.requested_by,'aspirations','aspiration_need_requested',NEW.id,NEW.created_at);
END;
CREATE TRIGGER net_aspiration_need_notification_decided AFTER UPDATE OF status ON net_aspiration_need_invitations
BEGIN
 UPDATE net_notifications SET read_at=COALESCE(read_at,CURRENT_TIMESTAMP)
 WHERE id='aspiration-request:'||NEW.id;
 INSERT INTO net_notifications(id,recipient_id,actor_id,category,event_type,source_id,created_at)
 VALUES('aspiration-response:'||NEW.id||':'||NEW.status,
 CASE WHEN NEW.last_actor_id=NEW.owner_id THEN NEW.member_id ELSE NEW.owner_id END,
 NEW.last_actor_id,'aspirations','aspiration_need_'||NEW.status,NEW.id,NEW.updated_at);
END;

-- One encouragement per authenticated person and aspiration, never a self-action.
CREATE TABLE net_aspiration_encouragements (
 aspiration_id TEXT NOT NULL REFERENCES net_aspiration_workspaces(id) ON DELETE CASCADE,
 actor_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(aspiration_id,actor_id)
);
CREATE TRIGGER net_aspiration_encouragement_guard BEFORE INSERT ON net_aspiration_encouragements
WHEN NOT EXISTS (SELECT 1 FROM net_aspiration_workspaces w WHERE w.id=NEW.aspiration_id
 AND w.owner_profile_id<>NEW.actor_id AND w.public_visibility='public'
 AND json_extract(w.document,'$.phase')='Croissance')
BEGIN SELECT RAISE(ABORT,'invalid_aspiration_encouragement'); END;
CREATE TRIGGER net_aspiration_encouragement_notification AFTER INSERT ON net_aspiration_encouragements
BEGIN
 INSERT INTO net_notifications(id,recipient_id,actor_id,category,event_type,source_id,created_at)
 SELECT 'aspiration-encouragement:'||NEW.aspiration_id||':'||NEW.actor_id,
 w.owner_profile_id,NEW.actor_id,'aspirations','aspiration_encouraged',
 NEW.aspiration_id||':'||NEW.actor_id,NEW.created_at FROM net_aspiration_workspaces w WHERE w.id=NEW.aspiration_id;
END;

-- Withdrawing an account removes its accepted contribution before identity FK cascades.
CREATE TRIGGER net_aspiration_member_withdraw_on_delete BEFORE DELETE ON net_identity_profiles
BEGIN
 UPDATE net_aspiration_need_invitations SET status='removed',last_actor_id=OLD.id,updated_at=CURRENT_TIMESTAMP
 WHERE member_id=OLD.id AND status IN ('pending','accepted');
END;

-- A recommendation names only a discoverable member already in the recommender's
-- accepted Circle. It is not consent to participate and never grants membership.
CREATE TABLE net_aspiration_need_recommendations (
 id TEXT PRIMARY KEY NOT NULL,
 aspiration_id TEXT NOT NULL REFERENCES net_aspiration_workspaces(id) ON DELETE CASCADE,
 need_id TEXT NOT NULL CHECK(length(need_id) BETWEEN 1 AND 120),
 owner_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 recommender_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 recommended_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 need_title TEXT NOT NULL CHECK(length(need_title) BETWEEN 1 AND 200),
 message TEXT NOT NULL DEFAULT '' CHECK(length(message)<=500),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(aspiration_id,need_id,recommender_id,recommended_id),
 CHECK(owner_id<>recommender_id AND owner_id<>recommended_id AND recommender_id<>recommended_id)
);
CREATE INDEX net_aspiration_recommendation_actor ON net_aspiration_need_recommendations(recommender_id,created_at);
CREATE TRIGGER net_aspiration_recommendation_guard BEFORE INSERT ON net_aspiration_need_recommendations
WHEN NOT EXISTS (
 SELECT 1 FROM net_aspiration_workspaces w, json_each(w.document,'$.resources') r
 WHERE w.id=NEW.aspiration_id AND w.owner_profile_id=NEW.owner_id
 AND w.public_visibility='public' AND json_extract(w.document,'$.phase') IN ('Initiation','Croissance')
 AND NOT (COALESCE(json_extract(w.document,'$.paused'),0)=1 AND COALESCE(json_extract(w.document,'$.pauseUntil'),'')>=date('now'))
 AND json_extract(r.value,'$.id')=NEW.need_id AND json_extract(r.value,'$.category')='person'
 AND json_extract(r.value,'$.title')=NEW.need_title AND COALESCE(json_extract(r.value,'$.confirmed'),0)=0
) OR NOT EXISTS (
 SELECT 1 FROM net_contacts c JOIN net_identity_profiles n ON n.id=NEW.recommended_id
 WHERE c.status='accepted' AND ((c.profile_a=NEW.recommender_id AND c.profile_b=NEW.recommended_id)
 OR (c.profile_b=NEW.recommender_id AND c.profile_a=NEW.recommended_id))
 AND n.discoverable=1 AND n.profile_visibility IN ('public','members')
)
BEGIN SELECT RAISE(ABORT,'invalid_aspiration_recommendation'); END;
CREATE TRIGGER net_aspiration_recommendation_notification AFTER INSERT ON net_aspiration_need_recommendations
BEGIN
 INSERT INTO net_notifications(id,recipient_id,actor_id,category,event_type,source_id,created_at)
 VALUES('aspiration-recommendation:'||NEW.id,NEW.owner_id,NEW.recommender_id,'aspirations',
 'aspiration_need_recommended',NEW.id,NEW.created_at);
END;
