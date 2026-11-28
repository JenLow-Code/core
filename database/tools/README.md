# Tools — Mon Studio, production registry

Applied 2026-11-28 to existing canonical `core` D1 (849e6b04-0672-4240-8eeb-35ad3acb8dcf) after user approval, successful isolated staging and CI. The legacy branch DB was not modified and no new DB was created. Historic Network migrations were not replayed.

Source: [Tools commit 2cebabe](https://github.com/JenLow-Code/Tools/commit/2cebabe4c0c4ae0bacfdbb358da33070ba1e2ea5). The two SQL files beside this register are exact snapshots of the executed feature migrations, not part of the old Network migration sequence; do not replay automatically.

- `0000_catalogue.sql`: 79 successful D1 statements, 64 products and 12 categories.
- `0001_studio.sql`: 6 successful D1 statements, 4 owner-scoped tables plus indexes.
- Production `PRAGMA foreign_key_check`: zero violations. Initial workspaces: zero. Staging same checks successful.
- Pre-migration Core time-travel bookmark: `0000000c-00000000-00005131-9787fcb867d7a84b6058eb2eafd0b9e1`. Restore is a disaster-recovery option only; it would revert all later shared database changes and must never be executed blindly.
- Gateway deployment: `9986a764-979e-415f-941b-6528a8037462`, version `df0975db-8b54-4fe4-8bcb-72c1314d8767`. Binding `CORE_DB` points to canonical Core; existing Security service preserved. Bundle SHA-256 `f0c3ab3404ac45dee9dd7e23436036bcc629a150e3fd4f0f3f134d07d8faf9b0`.
- Authenticated live two-account acceptance still requires user sessions. No Agenda or Music Engine changes.
