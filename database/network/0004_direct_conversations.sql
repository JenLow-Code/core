-- Direct text conversations are created only after accepted personal-code consent.
-- Collaboration/lesson conversations require their own authorized source services.
CREATE TABLE net_conversations (
 id TEXT PRIMARY KEY NOT NULL,
 contact_id TEXT UNIQUE NOT NULL REFERENCES net_contacts(id) ON DELETE CASCADE,
 type TEXT NOT NULL DEFAULT 'direct' CHECK(type='direct'),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE net_conversation_members (
 conversation_id TEXT NOT NULL REFERENCES net_conversations(id) ON DELETE CASCADE,
 profile_id TEXT NOT NULL REFERENCES net_identity_profiles(id) ON DELETE CASCADE,
 PRIMARY KEY(conversation_id,profile_id)
);
CREATE INDEX net_conversation_member_profile ON net_conversation_members(profile_id,conversation_id);
CREATE TRIGGER net_direct_conversation_consent BEFORE INSERT ON net_conversations
WHEN NOT EXISTS(SELECT 1 FROM net_contacts c WHERE c.id=NEW.contact_id AND c.status='accepted')
BEGIN
 SELECT RAISE(ABORT,'contact_required');
END;
CREATE TRIGGER net_direct_conversation_members AFTER INSERT ON net_conversations
BEGIN
 INSERT INTO net_conversation_members(conversation_id,profile_id)
 SELECT NEW.id,profile_a FROM net_contacts WHERE id=NEW.contact_id;
 INSERT INTO net_conversation_members(conversation_id,profile_id)
 SELECT NEW.id,profile_b FROM net_contacts WHERE id=NEW.contact_id;
END;
CREATE TABLE net_messages (
 seq INTEGER PRIMARY KEY AUTOINCREMENT,
 id TEXT UNIQUE NOT NULL,
 conversation_id TEXT NOT NULL REFERENCES net_conversations(id) ON DELETE CASCADE,
 sender_id TEXT NOT NULL,
 client_message_id TEXT NOT NULL CHECK(length(client_message_id) BETWEEN 1 AND 100),
 body TEXT NOT NULL CHECK(length(trim(body)) BETWEEN 1 AND 4000),
 sent_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(conversation_id,sender_id) REFERENCES net_conversation_members(conversation_id,profile_id) ON DELETE CASCADE,
 UNIQUE(conversation_id,sender_id,client_message_id)
);
CREATE INDEX net_messages_conversation_seq ON net_messages(conversation_id,seq DESC);
CREATE TABLE net_conversation_reads (
 conversation_id TEXT NOT NULL,
 profile_id TEXT NOT NULL,
 last_seq INTEGER NOT NULL CHECK(last_seq>=0),
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(conversation_id,profile_id),
 FOREIGN KEY(conversation_id,profile_id) REFERENCES net_conversation_members(conversation_id,profile_id) ON DELETE CASCADE
);
