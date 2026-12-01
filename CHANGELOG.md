# Changelog

All notable changes to this project are documented here. The format is
based on Keep a Changelog, and this project adheres to Semantic
Versioning.

## [1.0.0] - 2026-12-01

### Added
- Field Kit engine (`scripts/fieldkit.py`): read-only, zero-dependency,
  no-network expedition engine with `map` and `report` commands.
- Species taxonomy: habitats, specimens, deterministic traits, diets,
  food web with keystone/apex detection.
- Red List conservation statuses for at-risk code.
- Invasive-species detection from requirements.txt / package.json /
  go.mod.
- Optional git lineage (first-seen / last-seen / touches) with
  graceful degradation.
- Narration references: guide (fact wall, scene structure, cardinal
  rule), four personas, full field-data schema.
- Example habitat ("Everglades Analytics") with a deliberate
  prompt-injection specimen, its reproducible field data, and a full
  documentary.
- Test suites: functional, security, and integration (61 tests)
  including example-reproducibility enforcement.
- CI workflow (Python 3.10-3.13), SECURITY.md, MIT license.
