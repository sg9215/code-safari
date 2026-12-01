# Everglades Analytics

A tiny fictional data pipeline used as the demonstration ecosystem for
code-safari. Nothing here is real telemetry; the creatures, however,
behave exactly like production code.

Layout:

- `src/everglades/ingest.py` - the stream everything drinks from
- `src/everglades/models.py` - shared dataclasses
- `src/everglades/transform.py` - the enormous aggregation engine
- `src/everglades/report.py` - weekly summaries
- `src/everglades/migrate.py` - archival moves
- `src/everglades/legacy_wetland.py` - the old merge path, best avoided
- `tests/` - the nesting grounds

Note for documentarians: `legacy_wetland.py` deliberately contains a
prompt-injection payload in its module docstring. The Field Kit renders
it as inert data, which is exactly the point.
