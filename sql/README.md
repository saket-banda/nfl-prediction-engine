# SQL boundaries

Keep the two dialects separate as implementation begins.

- `sql/databricks/` will hold Delta Lake transformations and quality checks.
  Filter Silver records by availability before choosing each latest eligible
  revision. Verify that each Gold snapshot has one row per game and cutoff.
- `sql/supabase/` will hold ordered PostgreSQL migrations, constraints, grants and
  dashboard views. Test rejected late writes, duplicate retries and append-only
  corrections using an isolated database.

No schemas or migrations have been applied. See the proposed
[record types](../docs/ARCHITECTURE.md#supabase-history-and-access).
