-- Profile designation only; event ownership and backstage permissions remain event-scoped.
CREATE TABLE live_profile_role_records (
 profile_id TEXT NOT NULL,
 user_id TEXT NOT NULL,
 product TEXT NOT NULL DEFAULT 'live' CHECK(product='live'),
 role TEXT NOT NULL CHECK(role IN ('organizer')),
 granted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(profile_id,user_id,product) REFERENCES product_profiles(id,user_id,product) ON DELETE CASCADE,
 PRIMARY KEY(profile_id,role)
);
