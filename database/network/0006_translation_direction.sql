-- Explicitly declared reverse translation skill; existing pairs remain one-way.
ALTER TABLE net_profile_talents ADD COLUMN translation_bidirectional INTEGER NOT NULL DEFAULT 0 CHECK(translation_bidirectional IN (0,1) AND (translation_bidirectional=0 OR (name_key='traducteur' AND source_language IS NOT NULL AND target_language IS NOT NULL)));
