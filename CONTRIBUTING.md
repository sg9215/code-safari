# Contributing

Thanks for visiting the wetland. A few house rules:

- **Quality over quantity.** A small, tested, documented change beats
  a large impressive one.
- **Keep the engine honest.** The Field Kit makes zero network calls,
  executes nothing from the repository, and writes nothing into the
  scanned tree. Any PR that changes that must update SECURITY.md and
  the security tests in the same commit.
- **Keep the fun honest.** Narration features must respect the fact
  wall: creative voice, cited facts. New personas belong in
  `references/personas.md` and must never impersonate real people.
- **Tests are the release gate.** `python -m pytest tests/ -q` must
  pass. If you add behavior, add the test that fails without it.
- **The example cannot rot.** If you change the engine or
  `examples/habitat`, regenerate `examples/field_data.json` (see
  `tests/test_integration.py`) so the reproducibility test stays green.

Workflow: fork, feature branch, PR. Keep commits meaningful.
