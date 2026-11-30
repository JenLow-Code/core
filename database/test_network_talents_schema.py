"""Isolated test for the additive Network talent schema. Never opens a remote database."""
from pathlib import Path
import sqlite3

db = sqlite3.connect(":memory:")
db.execute("PRAGMA foreign_keys=ON")
db.executescript("""
CREATE TABLE net_identity_profiles(id TEXT PRIMARY KEY);
INSERT INTO net_identity_profiles VALUES ('alice'), ('bob');
""")
db.executescript((Path(__file__).parent / "network" / "0001_profile_talents.sql").read_text())
def add(id, profile, name_key, level):
    db.execute("INSERT INTO net_profile_talents(id,profile_id,name,name_key,level) VALUES(?,?,?,?,?)",
               (id,profile,'Piano',name_key,level))
def rejects(fn):
    try:
        fn()
    except sqlite3.IntegrityError:
        return
    raise AssertionError("Expected constraint failure")

add('ta','alice','piano',3)
add('tb','bob','piano',5)
rejects(lambda: add('dup','alice','piano',4))
rejects(lambda: add('orphan','missing','guitare',2))
rejects(lambda: add('bad','alice','guitare',6))
rejects(lambda: db.execute("UPDATE net_profile_talents SET can_teach=2 WHERE id='ta'"))
rejects(lambda: db.execute("UPDATE net_profile_talents SET source_language='fr' WHERE id='ta'"))
assert db.execute("SELECT visibility FROM net_profile_talents WHERE id='ta'").fetchone()==('members',)
db.execute("DELETE FROM net_identity_profiles WHERE id='alice'")
assert db.execute("SELECT id FROM net_profile_talents").fetchall()==[('tb',)]
assert db.execute("PRAGMA foreign_key_check").fetchall()==[]
print("Network talent schema: constraints, uniqueness, isolation and cascade passed.")
