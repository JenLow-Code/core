-- Separate Fire verse membership from reader bookmarks without losing prior saves.
CREATE TABLE net_bible_fire_verses (
 profile_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 id TEXT NOT NULL, reference TEXT NOT NULL, edition TEXT NOT NULL, text TEXT NOT NULL,
 added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(profile_id,id)
);
CREATE INDEX net_bible_fire_verses_recent ON net_bible_fire_verses(profile_id,added_at DESC,id);
INSERT INTO net_bible_fire_verses(profile_id,id,reference,edition,text,added_at)
 SELECT profile_id,id,reference,edition,text,added_at FROM net_bible_bookmarks;
