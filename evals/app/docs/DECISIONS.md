# Decisions

## D001 Keep data in JSON files — accepted (P01)
Context: Two people, one laptop, about 200 orders a month.
Decision: One JSON file per kind of record, read and written whole.
Rejected: SQLite — a schema and migrations for a few hundred rows.
Consequence: Every save rewrites the file, so only one command runs at a time.
Revisit when: loading takes longer than 200 ms.
