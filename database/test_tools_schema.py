"""Validate the Tools Mon Studio migrations against the canonical Core schema."""
from pathlib import Path
import sqlite3

root = Path(__file__).resolve().parent
db = sqlite3.connect(":memory:")
db.execute("PRAGMA foreign_keys=ON")

for path in sorted((root / "migrations").glob("*.sql")):
    db.executescript(path.read_text(encoding="utf8"))
# product_profiles is the shared Core profile contract already present in production.
# It is introduced by the separate Phase C1 profile-schema change, so keep this
# Tools migration test independently runnable while that PR is still pending.
db.executescript("""
CREATE TABLE IF NOT EXISTS product_profiles (
 id TEXT PRIMARY KEY,
 user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 product TEXT NOT NULL CHECK(product IN ('network','tools','production','live')),
 status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','suspended','disabled')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(user_id,product),
 UNIQUE(id,user_id,product)
);
""")

for path in sorted((root / "tools").glob("*.sql")):
    db.executescript(path.read_text(encoding="utf8"))
    assert db.execute("PRAGMA foreign_key_check").fetchall() == [], path.name

tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
expected = {
    "tool_catalog_categories", "tool_catalog_products", "tool_studio_workspaces",
    "tool_studio_studios", "tool_studio_furniture", "tool_studio_items",
    "tool_studio_room_templates", "tool_studio_scene_catalog", "tool_studio_zones",
    "tool_studio_decor", "tool_studio_item_movements",
}
assert expected <= tables, expected - tables

db.execute("INSERT INTO users(id,handle,display_name,email) VALUES('u1','tools-owner','Tools Owner','tools@example.test')")
db.execute("INSERT INTO product_profiles(id,user_id,product,status) VALUES('p-tools-u1','u1','tools','active')")
db.execute("INSERT INTO users(id,handle,display_name,email) VALUES('u2','other-owner','Other Owner','other@example.test')")
db.execute("INSERT INTO product_profiles(id,user_id,product,status) VALUES('p-tools-u2','u2','tools','active')")

db.execute("INSERT INTO tool_studio_workspaces(owner_user_id,owner_profile_id,revision) VALUES('u1','p-tools-u1',0)")
db.execute("""INSERT INTO tool_studio_studios(
 owner_user_id,id,name,style,locations_json,room_width_cm,room_height_cm,room_depth_cm,scene_style
) VALUES('u1','studio-1','Test studio','minimal','[]',400,250,350,'neon')""")
db.execute("""INSERT INTO tool_studio_furniture(
 owner_user_id,id,studio_id,kind,name,color,x,y,width,height,catalog_key,
 x_cm,y_cm,width_cm,height_cm,depth_cm,scale_status
) VALUES('u1','desk-1','studio-1','desk','Desk','#222222',100,100,300,120,
 'gear4music-3-tier-desk-black',40,100,152,96,55,'manufacturer')""")
db.execute("""INSERT INTO tool_studio_zones(
 owner_user_id,id,studio_id,zone_type,function_key,name,color,x_cm,y_cm,width_cm,height_cm
) VALUES('u1','zone-1','studio-1','functional','workstation','Poste de travail','#6d8fa8',20,120,160,100)""")
db.execute("""INSERT INTO tool_studio_decor(
 owner_user_id,id,studio_id,catalog_key,kind,name,surface,color,x_cm,y_cm,width_cm,height_cm,depth_cm
) VALUES('u1','decor-1','studio-1','rug','rug','Tapis','floor','#B68B58',20,210,160,24,220)""")
product_id = db.execute("SELECT id FROM tool_catalog_products WHERE legacy_key='focusrite-scarlett-2i2-4th'").fetchone()[0]
db.execute("""INSERT INTO tool_studio_items(
 owner_user_id,id,studio_id,product_id,name,brand,category,condition,status,
 ports_json,location,width_cm,height_cm,depth_cm,dimensions_status,asset_status
) VALUES('u1','item-1','studio-1',?,'Scarlett 2i2','Focusrite','interfaces',
 'Good','Available','{}','Bureau',18,4.75,11.7,'manufacturer','Available')""", (product_id,))
movement = db.execute("SELECT movement_type,owner_profile_id,to_status FROM tool_studio_item_movements WHERE item_id='item-1'").fetchone()
assert movement == ('created', 'p-tools-u1', 'Available'), movement

db.execute("UPDATE tool_studio_items SET asset_status='Lent out',location='Prêté' WHERE owner_user_id='u1' AND id='item-1'")
assert db.execute("SELECT movement_type FROM tool_studio_item_movements WHERE item_id='item-1' ORDER BY occurred_at DESC LIMIT 1").fetchone()[0] == 'status_and_location_changed'

try:
    db.execute("INSERT INTO tool_studio_workspaces(owner_user_id,owner_profile_id) VALUES('u1','p-tools-u2')")
except sqlite3.IntegrityError as exc:
    assert "active_tools_profile_required" in str(exc)
else:
    raise AssertionError("Cross-profile workspace insert was not rejected")

assert db.execute("PRAGMA foreign_key_check").fetchall() == []
assert db.execute("SELECT COUNT(*) FROM tool_studio_room_templates").fetchone()[0] == 3
assert db.execute("SELECT COUNT(*) FROM tool_studio_scene_catalog").fetchone()[0] >= 15
assert db.execute("SELECT scene_style FROM tool_studio_studios WHERE id='studio-1'").fetchone()[0] == 'neon'
print("PASS: Core + Tools migrations, scene schema, asset history and profile isolation")
