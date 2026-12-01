# Field Data Schema

`code-safari/field-data@1` - the deterministic output of
`scripts/fieldkit.py map`. Everything here is fact (as measured); the
narration is what the agent adds on top.

## Top-level sections

| Section | Contents |
| --- | --- |
| `schema` | Always `code-safari/field-data@1` |
| `generated` | ISO timestamp of the expedition |
| `root` | Ecosystem name + the path as given |
| `expedition` | files scanned, skip counts, git availability, notes |
| `ecosystem` | totals: lines, languages, biodiversity, habitats, specimens, food-web edges |
| `habitats[]` | directories that contain scanned files |
| `specimens[]` | scanned files |
| `food_web` | edge count, keystone IDs, apex IDs |
| `invasive_species[]` | declared third-party dependencies |
| `red_list[]` | specimens with a status other than `least-concern` |

## Habitats

- `relpath` (`"(root)"` for the repository root), `residents`, `lines`,
  `doc_words`, `todos`, `test_files`, `source_files`, `biodiversity`
  (distinct languages), `languages` (sorted).
- `climate`:
  - `test_ratio` = `test_files / source_files` (source = non-test
    files in a source language, *within that habitat*). 0.0 in a
    habitat with no source files.
  - `doc_richness` = documentation words/comments in the habitat.
  - `todo_density` = TODO markers per line.

## Specimens

Key fields: `relpath`, `language`, `kind` (`py-module` / `test` /
`file`), `lines`, `doc_words`, `todos`, `todo_samples[]` (marker, line,
sanitized text - capped at 10), `field_note` (sanitized first
docstring/comment line), `diet_local[]` (local imports resolved),
`diet_external[]` (unresolved/foreign imports, capped at 30),
`preyed_on_by[]` (who imports this, capped at 30), Python extras
(`functions`, `typed_functions`, `longest_function`, `classes`), git
extras (`first_seen`, `last_seen`, `touches`, `age_days`; null without
git), `traits[]`, `red_list{status, reason}`.

## Traits (deterministic thresholds)

| Trait | Trigger |
| --- | --- |
| `colossal` | `lines >= 500` |
| `diminutive` | `lines <= 15` |
| `prolific` | `functions >= 15` |
| `territorial` | `longest_function >= 60` lines |
| `irritable` | any TODO/FIXME/XXX/HACK marker |
| `elusive` | source-language file with zero documentation |
| `guardian` | test file (by path convention) |
| `ancient-lineage` | `age_days >= 365` (git only) |
| `restless-migrator` | `touches >= 20` (git only) |
| `apex-tendencies` | 10 or more imports (local + external) |
| `keystone` | imported by >= 3 local consumers |

## Red List statuses

| Status | Criteria (all heuristics) |
| --- | --- |
| `sanctuary` | test file - protected |
| `critically-untested` | >= 200 lines of source in a habitat with test ratio < 0.2; >= 3 TODO markers add to the stated reason |
| `endangered-legacy` | age >= 365 days AND >= 300 lines AND <= 2 lifetime touches |
| `vulnerable` | >= 5 TODO markers or a >= 100-line function |
| `least-concern` | no signals |

## Invasive species

Parsed from `requirements.txt`, `package.json` (dependencies and
devDependencies), and `go.mod` (require lines). Capped at 60. Whether
they are actually *used* is a diet question, answered by the food web.

## Known approximations (be honest when narrating)

- **Local import resolution is Python-only** and static: absolute
  imports are matched against every dotted suffix of a module's path;
  `from . import x` resolves via parent-package aliases;
  same-habitat candidates are preferred; ambiguity resolves to the
  first sorted path. Dynamic imports, importlib tricks and JS/TS
  cross-file edges are not tracked (JS/TS imports land in
  `diet_external`).
- **Test detection is by path convention** (`tests/` dirs, `test_*`,
  `*_test.*`, `*.spec.*`, `conftest`), not by execution.
- **doc_words** counts docstring words (Python, via AST) or
  comment-ish lines (other languages, by prefix).
- **Lineage requires git** and degrades to "unknown" without it; git
  output above 5 MB is abandoned for safety. When the expedition
  target is a subdirectory of a larger repository, git's
  root-relative paths are matched by "/"-boundary suffix, so
  identical relative paths in different subtrees may be conflated
  (first sorted match wins).
- **Red List statuses are leads, not bugs.** They are heuristics for
  narration and triage; verify before filing issues.

## Resource limits (security)

Max 2000 files per expedition (`--max-files`), max 1 MB per file,
directory depth 8, max 10 TODO samples and 40 expedition notes, git
subprocess time-boxed to 10 s with a fixed argument vector. Excluded
directories (`.git`, `node_modules`, `venv`, lock files, etc.) are
listed in the engine constants; extend with `--exclude`.
