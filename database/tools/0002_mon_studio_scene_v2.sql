-- Mon Studio v2: physical room geometry, scene catalog, zones, decor and asset register.
-- Additive migration on the existing canonical Core D1. No branch-specific database is created.

ALTER TABLE tool_studio_workspaces
  ADD COLUMN owner_profile_id TEXT REFERENCES product_profiles(id) ON DELETE CASCADE;

UPDATE tool_studio_workspaces
SET owner_profile_id = (
  SELECT id FROM product_profiles
  WHERE user_id = tool_studio_workspaces.owner_user_id
    AND product = 'tools'
    AND status = 'active'
)
WHERE owner_profile_id IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_tool_studio_workspaces_profile
  ON tool_studio_workspaces(owner_profile_id);

CREATE TRIGGER IF NOT EXISTS trg_tool_studio_workspace_profile_insert
BEFORE INSERT ON tool_studio_workspaces
WHEN NEW.owner_profile_id IS NULL OR NOT EXISTS (
  SELECT 1 FROM product_profiles
  WHERE id = NEW.owner_profile_id
    AND user_id = NEW.owner_user_id
    AND product = 'tools'
    AND status = 'active'
)
BEGIN
  SELECT RAISE(ABORT, 'active_tools_profile_required');
END;

CREATE TRIGGER IF NOT EXISTS trg_tool_studio_workspace_profile_update
BEFORE UPDATE OF owner_user_id, owner_profile_id ON tool_studio_workspaces
WHEN NEW.owner_profile_id IS NULL OR NOT EXISTS (
  SELECT 1 FROM product_profiles
  WHERE id = NEW.owner_profile_id
    AND user_id = NEW.owner_user_id
    AND product = 'tools'
    AND status = 'active'
)
BEGIN
  SELECT RAISE(ABORT, 'active_tools_profile_required');
END;

CREATE TABLE IF NOT EXISTS tool_studio_room_templates (
  id TEXT PRIMARY KEY,
  template_key TEXT NOT NULL UNIQUE,
  label TEXT NOT NULL,
  width_cm REAL NOT NULL CHECK(width_cm BETWEEN 120 AND 2000),
  height_cm REAL NOT NULL CHECK(height_cm BETWEEN 180 AND 1000),
  depth_cm REAL NOT NULL CHECK(depth_cm BETWEEN 100 AND 2000),
  description TEXT NOT NULL DEFAULT '',
  sort_order INTEGER NOT NULL DEFAULT 0,
  is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tool_studio_scene_catalog (
  id TEXT PRIMARY KEY,
  catalog_key TEXT NOT NULL UNIQUE,
  asset_type TEXT NOT NULL CHECK(asset_type IN ('furniture','decor')),
  kind TEXT NOT NULL,
  label TEXT NOT NULL,
  default_width_cm REAL NOT NULL CHECK(default_width_cm > 0),
  default_height_cm REAL NOT NULL CHECK(default_height_cm > 0),
  default_depth_cm REAL NOT NULL DEFAULT 1 CHECK(default_depth_cm > 0),
  image_url TEXT,
  image_source_url TEXT,
  image_source_name TEXT,
  image_kind TEXT NOT NULL CHECK(image_kind IN ('photo','illustration','css')),
  image_status TEXT NOT NULL DEFAULT 'source_linked' CHECK(image_status IN ('source_linked','verified','needs_review','fallback')),
  front_view_status TEXT NOT NULL DEFAULT 'unknown' CHECK(front_view_status IN ('front','oblique','unknown')),
  rights_status TEXT NOT NULL DEFAULT 'review_required' CHECK(rights_status IN ('review_required','cleared','not_applicable')),
  surface TEXT NOT NULL DEFAULT 'object' CHECK(surface IN ('wall','floor','ceiling','object')),
  style_tags_json TEXT NOT NULL DEFAULT '[]' CHECK(json_valid(style_tags_json) AND json_type(style_tags_json)='array'),
  finish_options_json TEXT NOT NULL DEFAULT '[]' CHECK(json_valid(finish_options_json) AND json_type(finish_options_json)='array'),
  anchor_types_json TEXT NOT NULL DEFAULT '[]' CHECK(json_valid(anchor_types_json) AND json_type(anchor_types_json)='array'),
  sort_order INTEGER NOT NULL DEFAULT 0,
  is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE tool_studio_studios ADD COLUMN room_width_cm REAL CHECK(room_width_cm IS NULL OR room_width_cm BETWEEN 120 AND 2000);
ALTER TABLE tool_studio_studios ADD COLUMN room_height_cm REAL CHECK(room_height_cm IS NULL OR room_height_cm BETWEEN 180 AND 1000);
ALTER TABLE tool_studio_studios ADD COLUMN room_depth_cm REAL CHECK(room_depth_cm IS NULL OR room_depth_cm BETWEEN 100 AND 2000);
ALTER TABLE tool_studio_studios ADD COLUMN room_template TEXT;
ALTER TABLE tool_studio_studios ADD COLUMN scene_style TEXT NOT NULL DEFAULT 'minimal'
  CHECK(scene_style IN ('minimal','industrial','neon','warm','live'));
ALTER TABLE tool_studio_studios ADD COLUMN scene_version INTEGER NOT NULL DEFAULT 2 CHECK(scene_version >= 1);
ALTER TABLE tool_studio_studios ADD COLUMN archived_at TEXT;

UPDATE tool_studio_studios
SET scene_style = CASE style
  WHEN 'industrial' THEN 'industrial'
  WHEN 'warm' THEN 'warm'
  WHEN 'live' THEN 'live'
  ELSE 'minimal'
END;

ALTER TABLE tool_studio_furniture ADD COLUMN catalog_key TEXT REFERENCES tool_studio_scene_catalog(catalog_key) ON DELETE RESTRICT;
ALTER TABLE tool_studio_furniture ADD COLUMN x_cm REAL CHECK(x_cm IS NULL OR x_cm BETWEEN 0 AND 2000);
ALTER TABLE tool_studio_furniture ADD COLUMN y_cm REAL CHECK(y_cm IS NULL OR y_cm BETWEEN 0 AND 1000);
ALTER TABLE tool_studio_furniture ADD COLUMN width_cm REAL CHECK(width_cm IS NULL OR width_cm BETWEEN 1 AND 2000);
ALTER TABLE tool_studio_furniture ADD COLUMN height_cm REAL CHECK(height_cm IS NULL OR height_cm BETWEEN 1 AND 1000);
ALTER TABLE tool_studio_furniture ADD COLUMN depth_cm REAL CHECK(depth_cm IS NULL OR depth_cm BETWEEN 1 AND 2000);
ALTER TABLE tool_studio_furniture ADD COLUMN finish_key TEXT;
ALTER TABLE tool_studio_furniture ADD COLUMN finish_color TEXT CHECK(finish_color IS NULL OR finish_color GLOB '#[0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f]');
ALTER TABLE tool_studio_furniture ADD COLUMN scale_status TEXT NOT NULL DEFAULT 'unknown'
  CHECK(scale_status IN ('manufacturer','user','estimated','unknown'));

ALTER TABLE tool_studio_items ADD COLUMN width_cm REAL CHECK(width_cm IS NULL OR width_cm BETWEEN 0.1 AND 2000);
ALTER TABLE tool_studio_items ADD COLUMN height_cm REAL CHECK(height_cm IS NULL OR height_cm BETWEEN 0.1 AND 1000);
ALTER TABLE tool_studio_items ADD COLUMN depth_cm REAL CHECK(depth_cm IS NULL OR depth_cm BETWEEN 0.1 AND 2000);
ALTER TABLE tool_studio_items ADD COLUMN dimensions_status TEXT NOT NULL DEFAULT 'unknown'
  CHECK(dimensions_status IN ('manufacturer','user','estimated','unknown'));
ALTER TABLE tool_studio_items ADD COLUMN dimensions_source_url TEXT;
ALTER TABLE tool_studio_items ADD COLUMN dimensions_source_name TEXT;
ALTER TABLE tool_studio_items ADD COLUMN scene_image_url TEXT;
ALTER TABLE tool_studio_items ADD COLUMN scene_image_kind TEXT CHECK(scene_image_kind IS NULL OR scene_image_kind IN ('photo','illustration'));
ALTER TABLE tool_studio_items ADD COLUMN acquired_at TEXT;
ALTER TABLE tool_studio_items ADD COLUMN purchase_price_minor INTEGER CHECK(purchase_price_minor IS NULL OR purchase_price_minor >= 0);
ALTER TABLE tool_studio_items ADD COLUMN purchase_currency TEXT CHECK(purchase_currency IS NULL OR (length(purchase_currency)=3 AND purchase_currency=upper(purchase_currency)));
ALTER TABLE tool_studio_items ADD COLUMN supplier TEXT;
ALTER TABLE tool_studio_items ADD COLUMN invoice_reference TEXT;
ALTER TABLE tool_studio_items ADD COLUMN warranty_expires_at TEXT;
ALTER TABLE tool_studio_items ADD COLUMN asset_status TEXT NOT NULL DEFAULT 'Available'
  CHECK(asset_status IN ('Available','In use','Lent out','Rented out','In repair','Sold','Lost','Retired'));
ALTER TABLE tool_studio_items ADD COLUMN archived_at TEXT;

UPDATE tool_studio_items
SET asset_status = CASE status
  WHEN 'In use' THEN 'In use'
  WHEN 'Lent out' THEN 'Lent out'
  WHEN 'Rented out' THEN 'Rented out'
  WHEN 'In repair' THEN 'In repair'
  WHEN 'Sold' THEN 'Sold'
  ELSE 'Available'
END;

ALTER TABLE tool_catalog_products ADD COLUMN dimensions_json TEXT NOT NULL DEFAULT '{}'
  CHECK(json_valid(dimensions_json) AND json_type(dimensions_json)='object');
ALTER TABLE tool_catalog_products ADD COLUMN dimensions_status TEXT NOT NULL DEFAULT 'unknown'
  CHECK(dimensions_status IN ('manufacturer','user','estimated','unknown'));
ALTER TABLE tool_catalog_products ADD COLUMN dimensions_source_url TEXT;
ALTER TABLE tool_catalog_products ADD COLUMN dimensions_source_name TEXT;
ALTER TABLE tool_catalog_products ADD COLUMN scene_image_kind TEXT
  CHECK(scene_image_kind IS NULL OR scene_image_kind IN ('photo','illustration'));

UPDATE tool_catalog_products
SET scene_image_kind = 'photo'
WHERE scene_image_review_status = 'front_verified'
  AND scene_image_url IS NOT NULL;

UPDATE tool_catalog_products
SET dimensions_json = json_object('widthCm',21.0,'heightCm',34.7,'depthCm',29.3),
    dimensions_status = 'manufacturer',
    dimensions_source_url = 'https://www.adam-audio.com/fr/serie-t/t7v/',
    dimensions_source_name = 'ADAM Audio — T7V'
WHERE brand = 'ADAM Audio' AND model = 'T7V';

UPDATE tool_catalog_products
SET dimensions_json = json_object('widthCm',44.2,'heightCm',4.655,'depthCm',25.973),
    dimensions_status = 'manufacturer',
    dimensions_source_url = 'https://focusrite.com/products/scarlett-18i20',
    dimensions_source_name = 'Focusrite — Scarlett 18i20 4th Gen'
WHERE brand = 'Focusrite' AND model = 'Scarlett 18i20 4th Gen';

UPDATE tool_catalog_products
SET dimensions_json = json_object('widthCm',18.0,'heightCm',4.75,'depthCm',11.7),
    dimensions_status = 'manufacturer',
    dimensions_source_url = 'https://focusrite.com/products/scarlett-2i2',
    dimensions_source_name = 'Focusrite — Scarlett 2i2 4th Gen'
WHERE brand = 'Focusrite' AND model = 'Scarlett 2i2 4th Gen';

CREATE TABLE IF NOT EXISTS tool_studio_zones (
  owner_user_id TEXT NOT NULL,
  id TEXT NOT NULL,
  studio_id TEXT NOT NULL,
  zone_type TEXT NOT NULL CHECK(zone_type IN ('free','functional')),
  function_key TEXT CHECK(function_key IS NULL OR function_key IN ('workstation','listening','recording','storage','instruments','live')),
  name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 80),
  color TEXT NOT NULL CHECK(color GLOB '#[0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f]'),
  x_cm REAL NOT NULL CHECK(x_cm >= 0),
  y_cm REAL NOT NULL CHECK(y_cm >= 0),
  width_cm REAL NOT NULL CHECK(width_cm > 0),
  height_cm REAL NOT NULL CHECK(height_cm > 0),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY(owner_user_id,id),
  FOREIGN KEY(owner_user_id,studio_id) REFERENCES tool_studio_studios(owner_user_id,id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tool_studio_decor (
  owner_user_id TEXT NOT NULL,
  id TEXT NOT NULL,
  studio_id TEXT NOT NULL,
  catalog_key TEXT REFERENCES tool_studio_scene_catalog(catalog_key) ON DELETE RESTRICT,
  kind TEXT NOT NULL CHECK(kind IN ('rug','wood_slats','acoustic_panel','led_bar','wall_mount','ceiling_cloud','window','diffuser','custom')),
  name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 80),
  surface TEXT NOT NULL CHECK(surface IN ('wall','floor','ceiling')),
  color TEXT NOT NULL DEFAULT '#B68B58' CHECK(color GLOB '#[0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f]'),
  finish_key TEXT,
  x_cm REAL NOT NULL CHECK(x_cm >= 0),
  y_cm REAL NOT NULL CHECK(y_cm >= 0),
  width_cm REAL NOT NULL CHECK(width_cm > 0),
  height_cm REAL NOT NULL CHECK(height_cm > 0),
  depth_cm REAL NOT NULL DEFAULT 1 CHECK(depth_cm > 0),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY(owner_user_id,id),
  FOREIGN KEY(owner_user_id,studio_id) REFERENCES tool_studio_studios(owner_user_id,id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tool_studio_item_movements (
  id TEXT PRIMARY KEY,
  owner_user_id TEXT NOT NULL,
  owner_profile_id TEXT NOT NULL REFERENCES product_profiles(id) ON DELETE CASCADE,
  item_id TEXT NOT NULL,
  movement_type TEXT NOT NULL CHECK(movement_type IN ('created','status_changed','location_changed','status_and_location_changed','loaned','returned','repair_started','repair_completed','sold','lost','retired')),
  from_status TEXT,
  to_status TEXT,
  from_location TEXT,
  to_location TEXT,
  note TEXT NOT NULL DEFAULT '',
  occurred_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  created_by TEXT,
  FOREIGN KEY(owner_user_id,item_id) REFERENCES tool_studio_items(owner_user_id,id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_tool_studio_zones_studio
  ON tool_studio_zones(owner_user_id,studio_id);
CREATE INDEX IF NOT EXISTS idx_tool_studio_decor_studio
  ON tool_studio_decor(owner_user_id,studio_id);
CREATE INDEX IF NOT EXISTS idx_tool_studio_item_movements_item_date
  ON tool_studio_item_movements(owner_user_id,item_id,occurred_at DESC);

CREATE TRIGGER IF NOT EXISTS trg_tool_studio_item_movement_created
AFTER INSERT ON tool_studio_items
BEGIN
  INSERT INTO tool_studio_item_movements(
    id,owner_user_id,owner_profile_id,item_id,movement_type,to_status,to_location,created_by
  )
  SELECT lower(hex(randomblob(16))),NEW.owner_user_id,w.owner_profile_id,NEW.id,'created',NEW.asset_status,NEW.location,NEW.owner_user_id
  FROM tool_studio_workspaces w
  WHERE w.owner_user_id=NEW.owner_user_id;
END;

CREATE TRIGGER IF NOT EXISTS trg_tool_studio_item_movement_updated
AFTER UPDATE OF asset_status,location ON tool_studio_items
WHEN OLD.asset_status IS NOT NEW.asset_status OR OLD.location IS NOT NEW.location
BEGIN
  INSERT INTO tool_studio_item_movements(
    id,owner_user_id,owner_profile_id,item_id,movement_type,from_status,to_status,from_location,to_location,created_by
  )
  SELECT
    lower(hex(randomblob(16))),
    NEW.owner_user_id,
    w.owner_profile_id,
    NEW.id,
    CASE
      WHEN OLD.asset_status IS NOT NEW.asset_status AND OLD.location IS NOT NEW.location THEN 'status_and_location_changed'
      WHEN OLD.location IS NOT NEW.location THEN 'location_changed'
      WHEN NEW.asset_status='Lent out' THEN 'loaned'
      WHEN OLD.asset_status='Lent out' AND NEW.asset_status='Available' THEN 'returned'
      WHEN NEW.asset_status='In repair' THEN 'repair_started'
      WHEN OLD.asset_status='In repair' AND NEW.asset_status='Available' THEN 'repair_completed'
      WHEN NEW.asset_status='Sold' THEN 'sold'
      WHEN NEW.asset_status='Lost' THEN 'lost'
      WHEN NEW.asset_status='Retired' THEN 'retired'
      ELSE 'status_changed'
    END,
    OLD.asset_status,NEW.asset_status,OLD.location,NEW.location,NEW.owner_user_id
  FROM tool_studio_workspaces w
  WHERE w.owner_user_id=NEW.owner_user_id;
END;

INSERT INTO tool_studio_room_templates(id,template_key,label,width_cm,height_cm,depth_cm,description,sort_order)
VALUES
  ('room-compact','compact','Compact',280,230,280,'Suggestion de départ pour une petite pièce, dimensions modifiables.',10),
  ('room-standard','standard','Standard',400,250,350,'Suggestion de départ pour un home studio polyvalent, dimensions modifiables.',20),
  ('room-spacious','spacious','Spacieux',550,280,450,'Suggestion de départ pour une pièce plus large, dimensions modifiables.',30)
ON CONFLICT(template_key) DO UPDATE SET
  label=excluded.label,width_cm=excluded.width_cm,height_cm=excluded.height_cm,
  depth_cm=excluded.depth_cm,description=excluded.description,sort_order=excluded.sort_order,is_active=1,
  updated_at=CURRENT_TIMESTAMP;

INSERT INTO tool_studio_scene_catalog(
  id,catalog_key,asset_type,kind,label,default_width_cm,default_height_cm,default_depth_cm,
  image_url,image_source_url,image_source_name,image_kind,image_status,front_view_status,rights_status,surface,
  style_tags_json,finish_options_json,anchor_types_json,sort_order
) VALUES
  ('scene-g4m-desk','gear4music-3-tier-desk-black','furniture','desk','Bureau studio 3 niveaux Gear4music',152,96,55,
   'https://r2.gear4music.com/media/137/1376784/1200/preview.jpg',
   'https://www.gear4music.com/Recording-and-Computers/modul-3-Tier-Pro-Audio-8U-Studio-Desk-Black/2FVY','Gear4music','photo','source_linked','front','review_required','object',
   '["industrial","live"]','["black","light-oak"]','["top-surface","rack-4u"]',10),
  ('scene-rack-8u','gear4music-8u-rack-black','furniture','rack','Rack studio 8U Gear4music',52,76,47,
   'https://r2.gear4music.com/media/50/506223/1200/preview_1.jpg',
   'https://www.gear4music.com/Recording-and-Computers/modul-8U-Studio-Rack-Cabinet-Black/33OX','Gear4music','photo','source_linked','front','review_required','object',
   '["industrial","live"]','["black"]','["rack-19-inch"]',20),
  ('scene-shelf-bludot','bludot-needwant-shelf','furniture','shelf','Étagère NeedWant Blu Dot',203.2,185.4,48.3,
   'https://cdn11.bigcommerce.com/s-kvxianwgwu/images/stencil/original/products/17216/237462/Shelving_system_Low-size-_No-cross___09866.1756133399.jpg?c=1',
   'https://bludot.com/products/needwant-shelving','Blu Dot','photo','source_linked','front','review_required','object',
   '["minimal","industrial","warm"]','["natural-wood","black"]','["shelf-surface"]',30),
  ('scene-km-omega','km-omega-pro-18820','furniture','stand','Support clavier K&M Omega Pro',97,60,57.5,
   'https://thumbs.static-thomann.de/thumb/padthumb600x600/pics/bdb/_46/463937/14511284_800.jpg',
   'https://www.k-m.de/en/keyboard-tables/18820-table-style-keyboard-stand-omega-pro-black','K&M / Thomann','photo','source_linked','oblique','review_required','object',
   '["industrial","live"]','["black","red"]','["keyboard-surface"]',40),
  ('scene-chair','studio-chair','furniture','stand','Chaise de studio',65,105,70,
   NULL,NULL,NULL,'css','verified','front','not_applicable','object',
   '["minimal","warm","live"]','["black","sand","wood"]','[]',50),
  ('scene-keyboard-stand','keyboard-stand-front','furniture','stand','Support clavier frontal',97,60,57.5,
   NULL,NULL,NULL,'css','verified','front','not_applicable','object',
   '["industrial","live"]','["black","red"]','["keyboard-surface"]',60),
  ('scene-speaker-stand','speaker-stand-front','furniture','stand','Pied d’enceinte',30,95,30,
   NULL,NULL,NULL,'css','verified','front','not_applicable','object',
   '["minimal","industrial","live"]','["black","white"]','["speaker-platform"]',70),
  ('scene-guitar-stand','guitar-stand-front','furniture','stand','Support guitare',40,70,35,
   NULL,NULL,NULL,'css','verified','front','not_applicable','object',
   '["minimal","industrial","warm","live"]','["black","chrome"]','["instrument-support"]',80),
  ('scene-machine-table','machine-table','furniture','shelf','Meuble machines / sampler',90,80,55,
   NULL,NULL,NULL,'css','verified','front','not_applicable','object',
   '["industrial","neon","live"]','["black","wood"]','["top-surface"]',90),
  ('scene-rug','rug','decor','rug','Tapis de studio',160,24,220,NULL,NULL,NULL,'css','verified','front','not_applicable','floor',
   '["warm","live"]','["neutral","patterned"]','[]',110),
  ('scene-wood-slats','wood-slats','decor','wood_slats','Parement bois / lattes',180,200,2,NULL,NULL,NULL,'css','verified','front','not_applicable','wall',
   '["warm","industrial"]','["oak","walnut","dark"]','[]',120),
  ('scene-acoustic-panel','acoustic-panel','decor','acoustic_panel','Panneau acoustique',60,120,8,NULL,NULL,NULL,'css','verified','front','not_applicable','wall',
   '["minimal","industrial","warm","live"]','["charcoal","sand","wood"]','[]',130),
  ('scene-led-bar','led-bar','decor','led_bar','Barre LED / néon',5,150,5,NULL,NULL,NULL,'css','verified','front','not_applicable','wall',
   '["neon","live"]','["cyan","magenta","violet","amber"]','[]',140),
  ('scene-wall-mount','wall-guitar-mount','decor','wall_mount','Support mural instrument',15,30,10,NULL,NULL,NULL,'css','verified','front','not_applicable','wall',
   '["minimal","industrial","warm","live"]','["black","chrome"]','[]',150),
  ('scene-ceiling-cloud','ceiling-cloud','decor','ceiling_cloud','Traitement acoustique plafond',160,60,10,NULL,NULL,NULL,'css','verified','front','not_applicable','ceiling',
   '["industrial","warm","live"]','["charcoal","wood"]','[]',160),
  ('scene-window','studio-window','decor','window','Fenêtre / vitrage',120,100,5,NULL,NULL,NULL,'css','verified','front','not_applicable','wall',
   '["minimal","warm"]','["clear","dark"]','[]',170)
ON CONFLICT(catalog_key) DO UPDATE SET
  asset_type=excluded.asset_type,kind=excluded.kind,label=excluded.label,
  default_width_cm=excluded.default_width_cm,default_height_cm=excluded.default_height_cm,default_depth_cm=excluded.default_depth_cm,
  image_url=excluded.image_url,image_source_url=excluded.image_source_url,image_source_name=excluded.image_source_name,
  image_kind=excluded.image_kind,image_status=excluded.image_status,front_view_status=excluded.front_view_status,
  rights_status=excluded.rights_status,surface=excluded.surface,style_tags_json=excluded.style_tags_json,
  finish_options_json=excluded.finish_options_json,anchor_types_json=excluded.anchor_types_json,
  sort_order=excluded.sort_order,is_active=1,updated_at=CURRENT_TIMESTAMP;
