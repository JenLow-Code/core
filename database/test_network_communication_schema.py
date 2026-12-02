"""Isolated test of Network communication migrations and existing contact backfill."""
from pathlib import Path
import sqlite3

db=sqlite3.connect(":memory:")
db.execute("PRAGMA foreign_keys=ON")
db.executescript("""
CREATE TABLE net_identity_profiles(id TEXT PRIMARY KEY);
INSERT INTO net_identity_profiles VALUES ('alice'),('bob'),('carol'),('dave');
""")
root=Path(__file__).parent/"network"
db.executescript((root/"0001_profile_talents.sql").read_text())
db.executescript((root/"0002_contact_codes.sql").read_text())
db.execute("INSERT INTO net_contacts(id,profile_a,profile_b,requested_by,status) VALUES('old','alice','bob','alice','accepted')")
db.execute("INSERT INTO net_contacts(id,profile_a,profile_b,requested_by,status) VALUES('pending','alice','carol','carol','pending')")
db.executescript((root/"0003_preferences_notifications.sql").read_text())
db.executescript((root/"0004_direct_conversations.sql").read_text())
assert db.execute("SELECT COUNT(*) FROM net_notifications").fetchone()==(3,)
assert db.execute("SELECT COUNT(*) FROM net_notifications WHERE read_at IS NULL").fetchone()==(1,)
db.execute("UPDATE net_contacts SET status='declined' WHERE id='pending'")
assert db.execute("SELECT COUNT(*) FROM net_notifications WHERE read_at IS NULL AND recipient_id='carol'").fetchone()==(1,)
db.execute("INSERT INTO net_contacts(id,profile_a,profile_b,requested_by,status) VALUES('new','alice','dave','alice','pending')")
assert db.execute("SELECT recipient_id FROM net_notifications WHERE id='contact-request:new'").fetchone()==('dave',)
def reject(sql):
    try:
        db.execute(sql)
    except sqlite3.IntegrityError:
        return
    raise AssertionError("Expected constraint failure")
reject("INSERT INTO net_profile_preferences(profile_id,shortcut_left,shortcut_right) VALUES('alice','fire','fire')")
reject("INSERT INTO net_profile_preferences(profile_id,shortcut_left,shortcut_right) VALUES('alice','unknown','bible')")
reject("INSERT INTO net_conversations(id,contact_id) VALUES('bad','new')")
db.execute("INSERT INTO net_conversations(id,contact_id) VALUES('chat','old')")
assert db.execute("SELECT profile_id FROM net_conversation_members ORDER BY profile_id").fetchall()==[('alice',),('bob',)]
reject("INSERT INTO net_messages(id,conversation_id,sender_id,client_message_id,body) VALUES('bad','chat','carol','x','Unauthorized')")
db.execute("INSERT INTO net_messages(id,conversation_id,sender_id,client_message_id,body) VALUES('ok','chat','alice','x','Hello')")
assert db.execute("SELECT COUNT(*) FROM net_messages").fetchone()==(1,)
assert db.execute("PRAGMA foreign_key_check").fetchall()==[]
print("Network communication migration: backfill, triggers, preference constraints and direct-chat consent passed.")

# Talent requests are not personal contact or chat consent.
db.executescript((root/"0005_talent_collaboration_requests.sql").read_text())
db.execute("INSERT INTO net_profile_talents(id,profile_id,name,name_key,level) VALUES('piano','bob','Piano','piano',3)")
reject("INSERT INTO net_talent_collaboration_requests(id,talent_id,requester_id,owner_id) VALUES('self','piano','bob','bob')")
reject("INSERT INTO net_talent_collaboration_requests(id,talent_id,requester_id,owner_id) VALUES('wrong','piano','alice','carol')")
db.execute("INSERT INTO net_talent_collaboration_requests(id,talent_id,requester_id,owner_id,message) VALUES('request','piano','dave','bob','Interested')")
reject("INSERT INTO net_talent_collaboration_requests(id,talent_id,requester_id,owner_id) VALUES('duplicate','piano','dave','bob')")
assert db.execute("SELECT recipient_id,actor_id,event_type FROM net_notifications WHERE source_id='request'").fetchall()==[('bob','dave','talent_collaboration_requested')]
before=db.execute("SELECT COUNT(*) FROM net_contacts").fetchone()
db.execute("UPDATE net_talent_collaboration_requests SET status='accepted',decided_at=CURRENT_TIMESTAMP WHERE id='request'")
assert db.execute("SELECT recipient_id,actor_id,event_type FROM net_notifications WHERE source_id='request' ORDER BY event_type").fetchall()==[('dave','bob','talent_collaboration_accepted'),('bob','dave','talent_collaboration_requested')]
assert db.execute("SELECT read_at IS NOT NULL FROM net_notifications WHERE id='talent-collaboration-request:request'").fetchone()==(1,)
reject("UPDATE net_talent_collaboration_requests SET status='declined' WHERE id='request'")
assert db.execute("SELECT COUNT(*) FROM net_contacts").fetchone()==before
assert db.execute("SELECT COUNT(*) FROM net_conversations").fetchone()==(1,)
assert db.execute("PRAGMA foreign_key_check").fetchall()==[]
print("Talent collaboration: ownership, uniqueness, transition, notifications and Circle isolation passed.")
