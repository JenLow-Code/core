-- Independent test permissions; never used to authorize real events.
CREATE TABLE live_test_event_role_records (
 test_event_id TEXT NOT NULL REFERENCES live_events_test_records(id) ON DELETE CASCADE,
 profile_id TEXT NOT NULL REFERENCES product_profiles(id) ON DELETE CASCADE,
 role TEXT NOT NULL CHECK(role IN ('Organisateur','Co-responsable','Participant')),
 PRIMARY KEY(test_event_id,profile_id,role)
);
CREATE TABLE live_mission_records (
 id TEXT PRIMARY KEY NOT NULL,
 event_id TEXT REFERENCES live_events_records(id) ON DELETE CASCADE,
 test_event_id TEXT REFERENCES live_events_test_records(id) ON DELETE CASCADE,
 role TEXT NOT NULL CHECK(length(trim(role)) BETWEEN 1 AND 80),
 description TEXT NOT NULL DEFAULT '' CHECK(length(description)<=1000),
 state TEXT NOT NULL DEFAULT 'open' CHECK(state IN ('open','closed')),
 CHECK((event_id IS NOT NULL)+(test_event_id IS NOT NULL)=1)
);
CREATE INDEX idx_live_mission_event ON live_mission_records(event_id,state);
CREATE INDEX idx_live_mission_test ON live_mission_records(test_event_id,state);
CREATE TABLE live_mission_application_records (
 id TEXT PRIMARY KEY NOT NULL,
 mission_id TEXT NOT NULL REFERENCES live_mission_records(id) ON DELETE CASCADE,
 profile_id TEXT NOT NULL REFERENCES product_profiles(id) ON DELETE CASCADE,
 note TEXT NOT NULL DEFAULT '' CHECK(length(note)<=1000),
 state TEXT NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','audition','accepted','declined','withdrawn')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(mission_id,profile_id)
);
CREATE TABLE live_event_proposal_records (
 id TEXT PRIMARY KEY NOT NULL,
 owner_profile_id TEXT NOT NULL,
 owner_user_id TEXT NOT NULL,
 product TEXT NOT NULL DEFAULT 'live' CHECK(product='live'),
 title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 200),
 concept TEXT NOT NULL CHECK(length(trim(concept)) BETWEEN 1 AND 1000),
 date_kind TEXT NOT NULL CHECK(date_kind IN ('date','week')),
 proposed_date TEXT NOT NULL CHECK(date(proposed_date) IS NOT NULL AND proposed_date=date(proposed_date)),
 venue TEXT NOT NULL CHECK(length(trim(venue)) BETWEEN 1 AND 300),
 invite_fingerprint TEXT NOT NULL,
 co_profile_id TEXT REFERENCES product_profiles(id),
 state TEXT NOT NULL DEFAULT 'awaiting_co_responsible' CHECK(state IN ('awaiting_co_responsible','accepted','declined','cancelled')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(owner_profile_id,owner_user_id,product) REFERENCES product_profiles(id,user_id,product),
 CHECK(co_profile_id IS NULL OR co_profile_id<>owner_profile_id),
 CHECK(state<>'accepted' OR co_profile_id IS NOT NULL)
);
CREATE INDEX idx_live_proposal_owner ON live_event_proposal_records(owner_profile_id,state);
CREATE INDEX idx_live_proposal_invite ON live_event_proposal_records(invite_fingerprint,state);
