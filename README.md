# Code Safari

**Your codebase as a nature documentary.**

[![CI](https://github.com/sg9215/code-safari/actions/workflows/ci.yml/badge.svg)](https://github.com/sg9215/code-safari/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue)](#)
[![Zero dependencies](https://img.shields.io/badge/dependencies-0-success)](#)
[![Network](https://img.shields.io/badge/network-none-success)](SECURITY.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

```text
      _________________
    /                 \        ~ an expedition in two artifacts ~
   |   ~ FIELD KIT ~   |      1. field_data.json ... facts, deterministic,
   |  read-only engine |         reproducible, injection-hardened
    \_________________/       2. the documentary ... the agent narrates
       |  o  |  o  |             those facts as wildlife cinema
       |_/|\_|_/|\_|
```

Code Safari is an [agent skill](SKILL.md) that sends a documentary crew
into any repository. A deterministic **Field Kit** engine scans the code
(read-only) and classifies what it finds as an ecosystem - habitats,
species with traits and diets, an import food web, invasive
dependencies, a Red List of at-risk code. The agent then narrates the
expedition in your chosen nature-documentary persona, with **every
concrete claim cited to field data**.

> And here - 46 lines of perfect calm - the stream every other
> creature drinks from. Remove it, and the wetland falls silent. *(s005,
> keystone: preyed on by three consumers)*
>
> - from [examples/documentary.md](examples/documentary.md), a full
>   documentary generated from the bundled sample repo

## The problem

- **Onboarding is forgettable.** New devs get a file tree and a wiki
  page; humans remember stories, not listings.
- **AI code summaries are dry and unverifiable.** A wall of text with
  no receipts - you cannot tell fact from hallucination.
- **Health signals don't move anyone.** "12 files have high technical
  debt" dies in a spreadsheet. "This 534-line colossus is critically
  untested, and its only guardian watches two behaviors" gets a laugh
  and a ticket.

Code Safari makes a repository *memorable* by casting it as wildlife -
then keeps the fun honest with a hard fact/data separation.

## Features

- **Field Kit engine** (`scripts/fieldkit.py`, stdlib only):
  - `map` - read-only expedition to `field_data.json`
  - `report` - deterministic, facts-only Field Report
- **Species taxonomy** - files become specimens with traits
  (`colossal`, `elusive`, `keystone`, `guardian`, `ancient-lineage`,
  `restless-migrator`, ...), diets and predators
- **Food web** - the local import graph: keystone species, apex
  predators, energy flow
- **Invasive species** - declared dependencies from `requirements.txt`,
  `package.json`, `go.mod`
- **Red List** - conservation statuses for code: `sanctuary`,
  `critically-untested`, `endangered-legacy`, `vulnerable`
- **Lineage** (optional) - git first-seen/last-seen/touch counts, with
  graceful degradation
- **Four narrator personas** - Reverent Naturalist, Giddy
  Herpetologist, Noir Field Correspondent, Arena Commentator
- **Fact wall** - narration must cite specimen IDs; embellishments get
  flagged in an appendix
- **Injection-hardened** - file content is sanitized to inert text;
  the bundled example repo ships a live prompt-injection specimen
  rendered harmless

## What makes it different

- **Not another gamified bug tracker.** No points, no combat, no
  streaks - observation, not competition. (If you want boss fights,
  that is a different, also fine, genre.)
- **Evidence-first entertainment.** The engine produces deterministic,
  reproducible facts; the narration is creative but citation-bound.
  Fun and receipts, in one deliverable.
- **Two artifacts, one skill**: a citable `field_data.json` / Field
  Report you can act on, and a documentary people will actually read.
- **Security-first by construction**: read-only, no network, no
  dynamic execution, path confinement, resource caps - all enforced by
  tests, not promises.

## Architecture

```text
 repository ──map──> field_data.json ──report──> Field Report (facts)
     (untrusted)          |
                     narration-guide + personas (references/)
                           |
                     agent narrates
                           v
                    documentary.md (creative, cited)
```

- `scripts/fieldkit.py` - the entire engine: walking, parsing (AST for
  Python, heuristics elsewhere), import-graph resolution, trait and
  Red List classification, report rendering. Stdlib only.
- `references/` - narration guide, persona pack, full schema doc with
  every threshold and approximation.
- `examples/habitat/` - a small fictional repo ("Everglades Analytics")
  exercising every mechanic, including a deliberate injection specimen;
  `examples/field_data.json` is its real output and
  `examples/documentary.md` its real documentary.
- `tests/` - functional, security, and integration suites, including a
  test that fails if the shipped example stops being reproducible.

## Installation

Requires Python 3.10+ (stdlib only; `git` optional for lineage).

```bash
git clone https://github.com/sg9215/code-safari.git
cd code-safari
```

For development:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest tests/ -q
```

## Usage

### As a standalone tool

```bash
# expedition (read-only; refuses to write inside the scanned repo)
python scripts/fieldkit.py map /path/to/repo -o field_data.json

# facts-only report
python scripts/fieldkit.py report field_data.json
```

Sample Field Report output:

```text
Ecosystem   : habitat
Scale       : 12 specimens across 4 habitats, 963 lines, 3 languages
...
RED LIST (at-risk code; heuristics, verify before acting)
  [CRITICALLY-UNTESTED] s006 src/everglades/legacy_wetland.py
      257 lines with only 0% test presence in habitat; 36 TODO/FIXME markers
```

### As an agent skill

Install the folder as a skill (see your agent's skill documentation),
then say things like *"do a code safari of this repo"* or *"narrate my
codebase like a nature documentary"*. The agent runs the expedition,
shows the Field Report, asks for a persona, and narrates. See
[SKILL.md](SKILL.md) for the full workflow.

### Try the bundled example

```bash
python scripts/fieldkit.py map examples/habitat --no-git -o /tmp/fd.json
python scripts/fieldkit.py report /tmp/fd.json
```

Then read [examples/documentary.md](examples/documentary.md).

## Configuration

| Flag | Default | Purpose |
| --- | --- | --- |
| `-o, --output` | stdout | field-data path; must be outside the scanned repo |
| `--max-files` | 2000 | expedition file cap |
| `--exclude DIR` | - | additional directory names to skip (repeatable) |
| `--no-git` | off | skip lineage collection |

Built-in skips: `.git`, `node_modules`, `venv`, `__pycache__`, `dist`,
`build`, lock files, and friends. Thresholds for traits and Red List
statuses are documented in
[references/field-data-schema.md](references/field-data-schema.md).

## Security model

Read-only expeditions, no network, no dynamic execution, one gated
git subprocess (fixed argv, 10 s timeout), path confinement (symlinks
pruned), ANSI/control-character sanitization of all file content,
resource caps throughout. Enforcement lives in
`tests/test_security.py`; the full model is in
[SECURITY.md](SECURITY.md). The example repo deliberately contains a
prompt-injection payload to demonstrate it renders inert.

## Testing

```bash
python -m pytest tests/ -q
```

61 tests across three suites: functional (engine facts, food web,
lineage, caps, determinism), security (read-only guarantee, path
confinement, injection/escape handling, static source hygiene, CLI
misuse), and integration (CLI round-trips plus an "example honesty"
test that fails if `examples/field_data.json` stops matching a fresh
run - the shipped example cannot silently rot or be fabricated).

## Known limitations

- Local import resolution is Python-only and static (documented
  approximations in the schema reference); JS/TS imports are recorded
  but not cross-resolved.
- Test detection is by path convention, not execution.
- Red List statuses are triage heuristics - leads to verify, not bugs
  to file.
- Metrics describe the current tree; lineage needs git and degrades
  gracefully without it.
- The documentary is only as good as its narrator; the citation rules
  in `references/narration-guide.md` are how the skill keeps
  narrators honest.

## License

[MIT](LICENSE)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Small, tested, documented
changes. New traits and personas are welcome; new network calls are
not.
