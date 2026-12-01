# Examples

- `habitat/` - "Everglades Analytics", a small fictional repository
  designed to exercise every Field Kit mechanic: keystone species, an
  apex predator, a 534-line colossus, a critically-untested legacy
  module, test guardians, invasive dependencies, and one deliberately
  venomous specimen (a prompt-injection payload in a docstring, kept
  to demonstrate that the Field Kit renders file content as inert
  data).
- `field_data.json` - the real output of
  `python scripts/fieldkit.py map examples/habitat --no-git`.
  A test in `tests/test_integration.py` regenerates this and fails if
  it stops matching, so the example cannot silently rot.
- `documentary.md` - a complete documentary narrated from that field
  data, following `references/narration-guide.md`, with citations and
  an embellishment appendix.
