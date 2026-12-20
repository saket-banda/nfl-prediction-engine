# Databricks jobs

This directory is reserved for job definitions and thin task entry points.
Phase 1 requires no workspace connection or compute. Before deploying any jobs,
verify the existing workspace, runtime compatibility, permissions and cost.

A future replay should accept a snapshot ID, forecast cutoff in UTC and code
revision. It should return input versions, row counts, rejected records and
output identifiers. Avoid hidden notebook state. Run transformations from the
tested Python package and versioned warehouse SQL. Validate each Delta layer
before promoting records from Bronze to Silver to Gold. Later scheduling
should stop on failed checks and reuse the same snapshot on retries.

See the [architecture](../docs/ARCHITECTURE.md) for availability rules.
