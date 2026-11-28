-- Additive feature migration, ONLY against the canonical Core D1 database.
-- Do not apply to the legacy jenlow-tools database. Requires reviewed production rollout.
CREATE TABLE IF NOT EXISTS tool_studio_workspaces (
 owner_user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
 revision INTEGER NOT NULL DEFAULT 0 CHECK(revision>=0),
 write_token TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tool_studio_studios (
 owner_user_id TEXT NOT NULL REFERENCES tool_studio_workspaces(owner_user_id) ON DELETE CASCADE,
 id TEXT NOT NULL,
 name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 120),
 style TEXT NOT NULL CHECK(style IN ('minimal','industrial','warm','live')),
 locations_json TEXT NOT NULL CHECK(json_valid(locations_json) AND json_type(locations_json)='array'),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(owner_user_id,id)
);
CREATE TABLE IF NOT EXISTS tool_studio_furniture (
 owner_user_id TEXT NOT NULL,
 id TEXT NOT NULL,
 studio_id TEXT NOT NULL,
 kind TEXT NOT NULL CHECK(kind IN ('desk','rack','shelf','stand','zone')),
 name TEXT NOT NULL,
 color TEXT NOT NULL,
 x INTEGER NOT NULL CHECK(x>=0), y INTEGER NOT NULL CHECK(y>=0),
 width INTEGER NOT NULL CHECK(width>=20 AND x+width<=1000),
 height INTEGER NOT NULL CHECK(height>=20 AND y+height<=600),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(owner_user_id,id),
 FOREIGN KEY(owner_user_id,studio_id) REFERENCES tool_studio_studios(owner_user_id,id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_tool_studio_furniture_studio ON tool_studio_furniture(owner_user_id,studio_id);
CREATE TABLE IF NOT EXISTS tool_studio_items (
 owner_user_id TEXT NOT NULL,
 id TEXT NOT NULL,
 studio_id TEXT NOT NULL,
 product_id TEXT REFERENCES tool_catalog_products(id) ON DELETE RESTRICT,
 name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 160),
 brand TEXT NOT NULL DEFAULT '', category TEXT NOT NULL, serial TEXT NOT NULL DEFAULT '',
 location TEXT NOT NULL DEFAULT '', condition TEXT NOT NULL CHECK(condition IN ('New','Excellent','Good','Fair','Needs repair')),
 status TEXT NOT NULL CHECK(status IN ('Available','In use','Lent out','Rented out','In repair','Sold')),
 ports_json TEXT NOT NULL DEFAULT '{}' CHECK(json_valid(ports_json) AND json_type(ports_json)='object'),
 placement_json TEXT CHECK(placement_json IS NULL OR (json_valid(placement_json) AND json_type(placement_json)='object')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(owner_user_id,id),
 FOREIGN KEY(owner_user_id,studio_id) REFERENCES tool_studio_studios(owner_user_id,id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_tool_studio_items_studio ON tool_studio_items(owner_user_id,studio_id);
