-- Additive Network-only migration. Apply only after confirming the deployed
-- net_identity_profiles table, backup and staging validation.
PRAGMA foreign_keys = ON;
CREATE TABLE net_profile_talents (
 id TEXT PRIMARY KEY NOT NULL,
 profile_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 70),
 name_key TEXT NOT NULL CHECK(length(name_key) BETWEEN 1 AND 140),
 level INTEGER NOT NULL CHECK(level BETWEEN 1 AND 5),
 description TEXT NOT NULL DEFAULT '' CHECK(length(description)<=2000),
 can_teach INTEGER NOT NULL DEFAULT 0 CHECK(can_teach IN (0,1)),
 wants_to_learn INTEGER NOT NULL DEFAULT 0 CHECK(wants_to_learn IN (0,1)),
 wants_tandem INTEGER NOT NULL DEFAULT 0 CHECK(wants_tandem IN (0,1)),
 visibility TEXT NOT NULL DEFAULT 'members' CHECK(visibility IN ('public','members','private')),
 source_language TEXT CHECK(source_language IS NULL OR length(source_language) BETWEEN 1 AND 80),
 target_language TEXT CHECK(target_language IS NULL OR length(target_language) BETWEEN 1 AND 80),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(profile_id,name_key),
 CHECK((source_language IS NULL AND target_language IS NULL) OR (source_language IS NOT NULL AND target_language IS NOT NULL))
);
