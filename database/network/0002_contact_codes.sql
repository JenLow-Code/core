-- Network-only additive migration: shareable codes and mutual contact consent.
CREATE TABLE net_contact_codes (
 profile_id TEXT PRIMARY KEY NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 code TEXT UNIQUE NOT NULL CHECK(length(code)=8 AND substr(code,1,4) NOT GLOB '*[^0-9]*' AND substr(code,5,4) NOT GLOB '*[^A-HJ-NP-Z]*'),
 attempt_bucket INTEGER NOT NULL DEFAULT 0,
 attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts BETWEEN 0 AND 10),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE net_contacts (
 id TEXT PRIMARY KEY NOT NULL,
 profile_a TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 profile_b TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 requested_by TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','accepted','declined')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK(profile_a<profile_b),
 CHECK(requested_by=profile_a OR requested_by=profile_b),
 UNIQUE(profile_a,profile_b)
);
CREATE INDEX net_contacts_b_status ON net_contacts(profile_b,status);
CREATE INDEX net_contacts_requester_status ON net_contacts(requested_by,status);
