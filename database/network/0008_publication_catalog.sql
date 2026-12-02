-- Network public snapshots are separate from private workspaces and personal bookmarks.
CREATE TABLE net_publications (
 id TEXT PRIMARY KEY NOT NULL,
 owner_profile_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 kind TEXT NOT NULL CHECK(kind IN ('bible','music','dream','semence')),
 visibility TEXT NOT NULL CHECK(visibility IN ('public','members','friends','private')),
 source_key TEXT,
 title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 200),
 search_text TEXT NOT NULL DEFAULT '',
 payload TEXT NOT NULL CHECK(json_valid(payload) AND length(payload)<=900000),
 audio_object_key TEXT,
 audio_mime TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(owner_profile_id,kind,source_key),
 CHECK((audio_object_key IS NULL AND audio_mime IS NULL) OR (kind='music' AND audio_object_key IS NOT NULL AND audio_mime IS NOT NULL))
);
CREATE INDEX net_publications_owner ON net_publications(owner_profile_id,kind,created_at DESC);
CREATE INDEX net_publications_discovery ON net_publications(kind,visibility,id);
-- The pointer can also refer to the existing derived talent publication. The gateway
-- validates ownership and visibility before setting or resolving the pointer.
CREATE TABLE net_featured_publications (
 profile_id TEXT PRIMARY KEY NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 publication_id TEXT NOT NULL
);
CREATE TABLE net_aspiration_workspaces (
 id TEXT PRIMARY KEY NOT NULL,
 owner_profile_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 document TEXT NOT NULL CHECK(json_valid(document) AND length(document)<=900000),
 revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>=1),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX net_aspirations_owner ON net_aspiration_workspaces(owner_profile_id,updated_at DESC);
CREATE TABLE net_aspiration_phase_history (
 aspiration_id TEXT NOT NULL REFERENCES net_aspiration_workspaces(id) ON DELETE CASCADE,
 phase TEXT NOT NULL CHECK(phase IN ('Rêve','Initiation','Croissance','Témoignage')),
 entered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(aspiration_id,phase)
);
CREATE TRIGGER net_aspiration_initial_phase AFTER INSERT ON net_aspiration_workspaces
BEGIN
 INSERT INTO net_aspiration_phase_history(aspiration_id,phase) VALUES(NEW.id,'Rêve');
END;
CREATE TRIGGER net_aspiration_phase_guard BEFORE UPDATE OF document ON net_aspiration_workspaces
WHEN json_extract(NEW.document,'$.phase')<>json_extract(OLD.document,'$.phase') AND NOT (
 (json_extract(OLD.document,'$.phase')='Rêve' AND json_extract(NEW.document,'$.phase')='Initiation') OR
 (json_extract(OLD.document,'$.phase')='Initiation' AND json_extract(NEW.document,'$.phase')='Croissance') OR
 (json_extract(OLD.document,'$.phase')='Croissance' AND json_extract(NEW.document,'$.phase')='Témoignage')
)
BEGIN SELECT RAISE(ABORT,'invalid_aspiration_phase'); END;
CREATE TRIGGER net_aspiration_record_phase AFTER UPDATE OF document ON net_aspiration_workspaces
WHEN json_extract(NEW.document,'$.phase')<>json_extract(OLD.document,'$.phase')
BEGIN
 INSERT INTO net_aspiration_phase_history(aspiration_id,phase) VALUES(NEW.id,json_extract(NEW.document,'$.phase'));
END;
