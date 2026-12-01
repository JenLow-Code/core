-- Private account-owned Network Bible bookmarks. No existing data is changed.
CREATE TABLE net_bible_bookmarks (
 profile_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 verse_id TEXT NOT NULL CHECK(length(verse_id) BETWEEN 1 AND 100),
 reference TEXT NOT NULL CHECK(length(reference) BETWEEN 1 AND 100),
 edition TEXT NOT NULL CHECK(edition='Louis Segond 1910'),
 verse_text TEXT NOT NULL CHECK(length(verse_text) BETWEEN 1 AND 4000),
 added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(profile_id,verse_id)
);
CREATE INDEX net_bible_bookmarks_recent ON net_bible_bookmarks(profile_id,added_at DESC,verse_id);
