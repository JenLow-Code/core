-- An authenticated direct message ending in a real, visible talent link creates one recipient notification.
-- The message and notification commit together; retries of the same message do not duplicate events.
CREATE TRIGGER net_talent_recommendation_notification AFTER INSERT ON net_messages
WHEN EXISTS (
 SELECT 1 FROM net_profile_talents t
 JOIN net_identity_profiles n ON n.id=t.profile_id
 JOIN product_profiles p ON p.id=n.id AND p.user_id=n.user_id AND p.product=n.product
 JOIN users u ON u.id=p.user_id
 WHERE length(t.id)=36 AND t.id=substr(NEW.body,-36)
 AND (NEW.body='https://network.jenlow.net/person/talent-'||t.id OR substr(NEW.body,-(length('https://network.jenlow.net/person/talent-')+37))=char(10)||'https://network.jenlow.net/person/talent-'||t.id)
 AND n.discoverable=1 AND n.profile_visibility IN ('public','members')
 AND t.visibility IN ('public','members') AND p.product='network' AND p.status='active' AND u.account_status='active'
)
BEGIN
 INSERT INTO net_notifications(id,recipient_id,actor_id,category,event_type,source_id,created_at)
 SELECT 'talent-recommendation:'||NEW.id||':'||m.profile_id,m.profile_id,NEW.sender_id,'talents','talent_recommended',NEW.id,NEW.sent_at
 FROM net_conversation_members m JOIN net_conversations v ON v.id=m.conversation_id
 JOIN net_contacts c ON c.id=v.contact_id AND c.status='accepted'
 WHERE m.conversation_id=NEW.conversation_id AND m.profile_id<>NEW.sender_id;
END;
