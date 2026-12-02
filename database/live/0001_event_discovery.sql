-- Live public catalogue; canonical Core migration.
-- Reuses the existing product_profiles composite identity key.
CREATE TABLE live_events_records (
 id TEXT PRIMARY KEY NOT NULL,
 slug TEXT NOT NULL UNIQUE CHECK(length(slug) BETWEEN 1 AND 100 AND slug NOT GLOB '*[^a-z0-9-]*' AND slug NOT LIKE '-%' AND slug NOT LIKE '%-' AND slug NOT LIKE '%--%'),
 owner_user_id TEXT NOT NULL,
 owner_profile_id TEXT NOT NULL,
 owner_product TEXT NOT NULL DEFAULT 'live' CHECK(owner_product='live'),
 title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 200),
 short_invitation TEXT CHECK(short_invitation IS NULL OR length(short_invitation)<=1000),
 starts_at TEXT,
 ends_at TEXT,
 timezone TEXT NOT NULL CHECK(length(trim(timezone)) BETWEEN 1 AND 100),
 venue_name TEXT,
 venue_address TEXT,
 status TEXT NOT NULL DEFAULT 'planned' CHECK(status IN ('planned','completed','cancelled')),
 publication_status TEXT NOT NULL DEFAULT 'draft' CHECK(publication_status IN ('draft','published','withdrawn')),
 approval_reference TEXT,
 publication_approved_at TEXT,
 published_at TEXT,
 completed_at TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(owner_profile_id,owner_user_id,owner_product) REFERENCES product_profiles(id,user_id,product) ON DELETE RESTRICT,
 CHECK(starts_at IS NULL OR (strftime('%Y-%m-%dT%H:%M:%SZ',starts_at) IS NOT NULL AND starts_at=strftime('%Y-%m-%dT%H:%M:%SZ',starts_at))),
 CHECK(ends_at IS NULL OR (strftime('%Y-%m-%dT%H:%M:%SZ',ends_at) IS NOT NULL AND ends_at=strftime('%Y-%m-%dT%H:%M:%SZ',ends_at))),
 CHECK(starts_at IS NULL OR ends_at IS NULL OR ends_at>starts_at),
 CHECK(publication_status<>'published' OR (
   starts_at IS NOT NULL AND ends_at IS NOT NULL AND
   venue_name IS NOT NULL AND length(trim(venue_name))>0 AND
   venue_address IS NOT NULL AND length(trim(venue_address))>0 AND
   approval_reference IS NOT NULL AND length(trim(approval_reference))>0 AND
   publication_approved_at IS NOT NULL AND published_at IS NOT NULL
 )),
 CHECK((status='completed' AND completed_at IS NOT NULL AND starts_at IS NOT NULL AND ends_at IS NOT NULL
       AND julianday(completed_at) IS NOT NULL AND julianday(completed_at)>=julianday(starts_at))
       OR (status<>'completed' AND completed_at IS NULL))
);
CREATE INDEX idx_live_events_public_upcoming ON live_events_records(publication_status,status,ends_at,starts_at,id);
CREATE INDEX idx_live_events_owner ON live_events_records(owner_profile_id,owner_user_id,owner_product);
