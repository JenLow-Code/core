-- Network-owned contact codes and bilateral contact requests.
CREATE TABLE net_contact_codes (
 profile_id TEXT PRIMARY KEY NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 code TEXT NOT NULL UNIQUE CHECK(length(code)=32 AND code NOT GLOB '*[^0-9a-f]*')
);
CREATE TABLE net_contact_requests (
 id TEXT PRIMARY KEY NOT NULL,
 sender_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 recipient_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','accepted','declined')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK(sender_id<>recipient_id)
);
CREATE UNIQUE INDEX net_contact_request_pair ON net_contact_requests(min(sender_id,recipient_id),max(sender_id,recipient_id));
CREATE INDEX net_contact_request_recipient ON net_contact_requests(recipient_id,status);
CREATE INDEX net_contact_request_sender ON net_contact_requests(sender_id,status);
