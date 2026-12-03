CREATE TABLE net_bible_bookmarks (
 profile_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 id TEXT NOT NULL, reference TEXT NOT NULL, edition TEXT NOT NULL, text TEXT NOT NULL,
 added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(profile_id,id)
);
CREATE INDEX net_bible_bookmarks_profile ON net_bible_bookmarks(profile_id,added_at DESC);
