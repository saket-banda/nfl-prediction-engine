# Databricks jobs

Planned boundary for job definitions and thin task entry points. No workspace
or compute is configured. Choose the runtime and lock compatible dependencies
during pipeline design.

A future replay should accept a snapshot ID, forecast cutoff in UTC and code
revision. It should return input versions, row counts, rejected records and
output identifiers. Avoid hidden notebook state. Run transformations from the
tested Python package and versioned warehouse SQL.

See the [architecture](../docs/ARCHITECTURE.md) for availability rules.
