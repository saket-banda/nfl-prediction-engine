# SQL boundaries

Keep the two dialects separate as implementation begins.

- `databricks/` will hold warehouse transformations, availability filters and
  quality checks. Select each eligible source version before joining it to
  a game. Verify uniqueness at the intended grain after every join.
- `supabase/` will hold ordered PostgreSQL migrations, constraints, grants and
  dashboard views. Test rejected late writes, duplicate retries and append-only
  corrections using an isolated database.

No schemas or migrations have been applied. See the proposed
[record types](../docs/ARCHITECTURE.md#supabase-history-and-access).
