-- Private scripture saved for prayer, independently of Fire bookmarks.
CREATE TABLE net_bible_prayer_verses (
 profile_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 id TEXT NOT NULL CHECK(length(id) BETWEEN 1 AND 100),
 reference TEXT NOT NULL CHECK(length(reference) BETWEEN 1 AND 100),
 edition TEXT NOT NULL CHECK(edition='Louis Segond 1910'),
 text TEXT NOT NULL CHECK(length(text) BETWEEN 1 AND 4000),
 added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(profile_id,id)
);
CREATE INDEX net_bible_prayer_verses_recent ON net_bible_prayer_verses(profile_id,added_at DESC,id);
