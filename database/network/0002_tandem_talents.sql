-- Additive Network profile migration; staging, backup and explicit production approval required.
ALTER TABLE net_profile_talents ADD COLUMN tandem_talents TEXT NOT NULL DEFAULT '[]'
 CHECK(length(tandem_talents)<=4096 AND json_valid(tandem_talents) AND json_type(tandem_talents)='array');
