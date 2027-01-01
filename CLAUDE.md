# PyGlossary instructions

## Git

- Do not add files to `.gitignore` without explicit user approval. If a file is commonly ignored but is not already tracked, ask before committing it.
- Never publish a security advisory unless the user explicitly asks to publish it.
- Use commit subjects in the form `type(scope): summary`, for example `test(babylon_bgl): add coverage fixtures, plugin coverage: %60 -> %97`. For test commits that change plugin coverage, include the before/after percentages.
- When the user says "commit", write the commit message based only on `git diff`. Ignore what the agent has done and what commit it was based on: the user may have amended changes to the last commit or modified the code before asking to commit.

## Quality checks

- At the end of every task, run `ruff format` and `ruff check --fix`. Resolve any remaining Ruff errors before completing the task.
- To run tests for a plugin, for example FreeDict, `cd tests` then run `python -m unittest freedict_glos_test.py`.

## Code style

- Do not automatically add anything to a module's `__all__` unless it is imported from another module.

## Documentation

### Command-line arguments

Quote command-line arguments when needed, such as arguments containing brackets or spaces. In the character lists below, `\x20`, `\t`, `\n`, and `\r` denote space, tab, newline, and carriage return.

#### Unix-like / POSIX shells (`sh`, `bash`, `zsh`)

- Characters: `` \x20\t\n\r|&;()<>$\x60\x5c"'*?[]#~!{}=^ ``
- Quoting: use `shlex.quote` or `shlex.join`.

#### Windows (`cmd.exe` and PowerShell)

- Do not use `shlex`; use platform-appropriate quoting. Prefer showing commands that take argv without a shell. `subprocess.list2cmdline` is only for CreateProcess/MSVCRT argv quoting, not `cmd.exe` metacharacters.
- `cmd.exe`:
  - Characters: `` \x20\t\n&|<>^"%!,;=*?\x5c ``
  - Single quotes are literal characters, so `shlex.quote` quoting and `& | < > ^ %` protection fail.
- PowerShell:
  - Characters: `` \x20\t\n&|;(){}<>"'$\x60@,*?[]#~%? ``
  - Simple single-quoted strings work, but embedded `'` needs `''`, and native-argument quoting differs.

#### All platforms

- NUL (`\x00`) cannot appear in any command-line argument.

## Plugin imports

- Do not import one plugin from another plugin, or from any other part of the code base, except from that plugin's own tests. If shared code is needed, move it to a shared module instead. Only break this rule when the user explicitly asks for it.

## Supported formats table

- When adding a new reader or writer, update the "Supported formats" table in `README.md` in the same change: add a row for a new format, and set its Read or Write cell to ✅.
- Use exactly these cell glyphs, copied from the existing table: `✅` (supported), `❌` (will not be supported), or a blank cell (not yet supported). Do not use variants like `✓`, `☑`, or `✗`.

## Tests

- Most importantly, avoid calling private methods or functions directly; call the public user-facing function that uses them instead.
- Prioritize high-level tests over tests of internal helpers.
- For plugins, cover as much code as possible through glossary conversion tests (like `test_convert_*` in `tests/*_glos_test.py`).
- For plugins, when asked to add tests or increase coverage, add fixtures that target uncovered branches, then run `python scripts/test-cover-html-plugin.py <plugin>`. Continue until plugin coverage is over 95%; if that is not possible because code is unreachable or vendored, report the remaining gaps.
- Plugins under `~/.pyglossary/plugins/` are user plugins and are discovered by PyGlossary automatically. Use them as installed when testing: do not copy them into `pyglossary/plugins/` and do not modify their source code.
- Keep each test fixture under 16 KB and the overall fixture size under 100 KB.
- Use `en-en` (English to English) fixtures unless asked otherwise.
- The HtmlDir writer is for manual testing; do not automatically use it to add a test for a functionality.

## Test data

Fixtures live under `tests/data/` and use this naming scheme:

`<entry-count>-<source-lang>-<target-lang>[<variant>].<ext>`

Examples: `14-en-en.tei`, `14-en-en.txt`, `14-en-en.csv`.

- Count: the numeric prefix must equal the actual entry count, including entries pulled in through XInclude. Do not copy another fixture's number.
- Do not zero-pad new fixture names: use `14-en-en.tei`, not `014-en-en.tei`.
- Never count entries by hand. After creating or changing a fixture, run `python scripts/fixture-count.py <path> --rename` (or without `--rename` to only check); it reads the file with the real reader and fixes the prefix. Files that are only the target of an `xi:include` are auxiliary and keep the parent's prefix.
- Language codes: lowercase ISO 639 codes joined by a hyphen, in source-target order: `en-en`, `en-de`, `en-fa`, `ja-en`.
- Variants: use a descriptive suffix for a test option or output behavior, for example `-remove_font_b`, `-sd`, or `-sd-merge-syns`.
- Versions: never add `-v2`, `-v4`, or `-v6` merely because an output was regenerated. Replace the canonical expected output instead. Add a version suffix only when the reader itself is changed and its output changes accordingly, so the version identifies the expected output for that reader behavior; then update the test to reference the new version.
- Derived fixtures: keep the source fixture's base name across conversions. For example, `14-en-en.tei` produces `14-en-en.txt`, `14-en-en.csv`, `14-en-en.json`, and `14-en-en.txt.quickdic`. Directory-based outputs follow the same pattern, for example `14-en-en-sd/14-en-en.ifo`.
- Maintenance: when a fixture is added, renamed, or changed, regenerate all derived expected outputs, update test checksums, and remove obsolete files and references.
- Formatting: always format new TEI or XML test data as indented XML, using tabs for indentation.
- Provenance: do not claim a fixture is part of, published by, maintained by, or endorsed by an upstream project (for example FreeDict) unless that is true. Use neutral wording such as “synthetic sample for PyGlossary tests”, and do not use upstream project names as the fixture publisher or Home link.
- Source credit: when a fixture contains one or more entries copied from an upstream dictionary, name the original dictionary (title, language pair, and edition or version when known) and its license in the TEI header, in `sourceDesc` and `publicationStmt` `<p>` elements. Do not add a `<publisher>` element for the upstream project, and state that the fixture is not published by it.

## Release notes

When creating or editing `doc/releases/X.Y.Z.md`:

- Ignore **uncommitted** changes; base release notes only on commits since the previous tag.

- **Do not list bug fixes, improvements or any changes for features (plugins, UI types etc) that did NOT exist in the previous tag.**

- Do **not** list changes under `doc/dev/`; these are internal development notes.

### Source material

- Compare commits since the previous tag: `git log <prev-tag>..HEAD --no-merges`.
- Start from the draft generated by `scripts/create-release/create-release-notes.py`, then review and curate it; the script's categorization is a starting point, not final.
- Follow the section layout in recent files (for example, `doc/releases/5.3.0.md` and `doc/releases/5.4.0.md`): Compatibility changes, Bug fixes (security / core / plugins / user interface), Features, Improvements, Documentation, Automated testing, Refactoring and cleanup, Other changes, New Contributors, Full Changelog link.
- `### Other changes` should be the last content section, immediately before `## New Contributors`.
- End with: `**Full Changelog**: https://github.com/ilius/pyglossary/compare/<prev-tag>...<new-tag>`.

### Issue and pull request links

Use full GitHub URLs (not bare `#562` shorthand) for portability off github.com:

- Issues: `[#562](https://github.com/ilius/pyglossary/issues/562)`.
- Pull requests: `PR [#716](https://github.com/ilius/pyglossary/pull/716) by [@username](https://github.com/username)`.
- Introduce an issue or pull request link with a comma: `Fix parsing, [#562](https://github.com/ilius/pyglossary/issues/562)`. Do not wrap the link in parentheses.
- Resolve every `#NNN` through the GitHub API before writing notes: a result with `pull_request` is a pull request, otherwise it is an issue. The release-notes script caches results in `scripts/create-release/github-refs.csv`; use `--no-github-lookup` to generate notes from cached data only. Cache entries are always sorted numerically by ID.
- Do **not** treat anything inside backticks as an issue or pull request link. Leave inline code literal — for example, `&#160;`, `#CONTENTS_LANGUAGE:`, config keys, and similar are not GitHub references.

### Links to files in this repository

Do **not** use relative links (for example, `../p/tmx.md`) in release notes. Release notes are copied into GitHub releases **and** kept under `doc/releases/`; relative paths break in one of those contexts.

Use root-relative paths starting with `/` instead, for example `[Babylon BGL](/doc/p/babylon_bgl.md)`.

### Compatibility changes

Use `### Compatibility changes` for breaking changes and removals that affect existing users, such as removed plugins or readers, changed defaults, renamed options, and file-format changes that make existing files read differently.

- Link affected format names to `/doc/p/`.

### New read/write format functionalities

For every new reader, writer, or format:

1. **Link to plugin doc** — use root-relative links to `doc/p/`, for example `[Babylon BGL](/doc/p/babylon_bgl.md)`.
1. **Brief description** — what the format is (file type, origin, typical tools).
1. **Use case** — why someone would convert it with PyGlossary; prefix with *Use case:*.

Example:

```markdown
- **[TMX](/doc/p/tmx.md)** reader, PR [#716](https://github.com/ilius/pyglossary/pull/716) by [@username](https://github.com/username) — Translation Memory eXchange XML (`.tmx`). *Use case:* import source/target pairs from CAT tools as glossary entries.
```

Read `doc/p/<plugin>.md` (or the plugin source) for accurate descriptions.

In **Compatibility changes**, link format names to `/doc/p/` when a specific plugin is affected.

### Features

Under `### Features`, use subsections in this order:

- `#### New read/write format functionalities`
- `#### New core features` — new core functionality and plugin API additions that affect conversions from every user interface, including new configuration parameters (shown in General Options in all UIs), new `pyglossary/sort_modules/` modules, new `pyglossary.flags` values, and core entry/HTML detection changes.
- `#### New command-line features` — main `pyglossary` conversion flags/options and standalone CLI tools (`pyglossary-view` / `view-glossary`, `pyglossary-diff` / `diff-glossary`); also mention new command-line flags tied to new configuration parameters here, even when those parameters are already listed under New core features. Do **not** list GUI launcher flags (`--ui`, `--tkw`, `--qt6`, `--gtk4`, and so on) here.
- `#### New user interface features` — Gtk, Tk, Qt, web, and other graphical or interactive front ends (include related launcher flags here).

List each feature in the most specific subsection. Only duplicate a bullet when new command-line flags must also be listed under **New command-line features**.

### Improvements

Use `### Improvements` for enhancements to **existing** functionality (not wholly new plugins, UIs, formats, or CLI tools). Examples: richer reader output, better Gtk/Tk behavior that is not a bug fix.

- Link to `/doc/p/` when naming an existing format plugin.
- Do not put regressions or security fixes here — use the Bug fixes sections.

### Documentation

Use `### Documentation` for documentation-only changes, including `README.md`, `ARCHITECTURE.md`, files under `doc/`, plugin documentation, examples, docstrings, and documentation assets.

- Document changes to the plugin API, configuration parameters, and generated documentation here, even when the corresponding code change is listed under **New core features**.
- Do not list behavior changes, bug fixes, or new format/UI features here.

### Bug fixes

- Fixes during development of a new plugin, writer, UI, or other feature belong in the feature bullet, not under Bug fixes.
- Do not list fixes for warnings, options, or behavior introduced earlier in the same release cycle; fold them into the feature bullet or omit them.
- Omit implementation/refactor notes for brand-new code from Bug fixes and Other changes unless they fix pre-existing behavior.

Bug fixes are only for regressions or fixes to behavior already present in the previous release.

Group bug fixes into `###` sections in this order, omitting empty sections:

- `### Bug fixes (security)` — always first when present; path traversal, unsafe file writes, and similar vulnerabilities.
- `### Bug fixes (core)` — library, plugin loading, conversion pipeline, CLI flags/parsing shared across UIs.
- `### Bug fixes (plugins)` — format-specific readers/writers; link to `/doc/p/` when naming a format.
- `### Bug fixes (user interface)` — Gtk, Tk, Qt, web, and other graphical or interactive-terminal UIs; list terminal UI bugs before GUI bugs. Prefix entries with the UI module name (`ui_gtk3`, `ui_gtk4`, `ui_qt6`, `ui_slint`, `ui_tk`, `ui_wx`, `ui_web`, `ui_cmd_interactive`); do not use a bare `ui:` prefix or `ui/...` paths. Standalone CLI tools (`view-glossary`, `diff-glossary`) are not user interface — use Bug fixes (core) or **New command-line features** as appropriate.

### Automated testing

Use `### Automated testing` for test-suite changes, fixtures, coverage changes, and test tooling.

- Report overall coverage (main and UI test suites combined) and plugin-directory coverage for both the previous tag and the current release, with statement and branch percentages.
- Summarize the coverage change in a small table.
- Report statement coverage as `covered_lines / num_statements` and branch coverage as `covered_branches / num_branches`; do not label coverage.py's combined `percent_covered` as statement coverage.
- To re-calculate them, run the main and UI test suites at both refs with branch coverage enabled, combine the data, and report the totals for `pyglossary/` and for `pyglossary/plugins/`, for example:

  ```sh
  cd tests
  coverage run --branch --rcfile=../pyproject.toml --data-file=/tmp/cov-main -m unittest ./*_test.py
  cd ..
  coverage run --branch --rcfile=pyproject.toml --data-file=/tmp/cov-ui --source=pyglossary.ui --omit='*/pyglossary/ui/tests/*' --omit='*/pyglossary/ui/wcwidth/*' -m unittest discover -s pyglossary/ui/tests -p '*_test.py'
  coverage combine --data-file=/tmp/cov-combined /tmp/cov-main /tmp/cov-ui
  coverage json --data-file=/tmp/cov-combined --include='*/pyglossary/*' --omit='*/pyglossary/plugin_lib/*' --omit='*/pyglossary/ui/tests/*' --omit='*/pyglossary/ui/wcwidth/*' -o /tmp/cov-overall.json
  coverage json --data-file=/tmp/cov-combined --include='*/pyglossary/plugins/*' -o /tmp/cov-plugins.json
  ```

### Refactoring and cleanup

Use `### Refactoring and cleanup` for internal code changes with no user-visible behavior change, such as splitting methods, renames, dead-code removal, and module moves.

- Do not list behavior changes or bug fixes here.

### Other changes

Use `### Other changes` for changes that do not fit elsewhere, such as packaging, build/CI, tooling, metadata and description updates, and maintenance.

### New Contributors

List contributors whose **first commit to this repo** falls in the current release cycle (`<prev-tag>..HEAD`).

- Do **not** include users who had commits in or before the previous tag — they are not new contributors, even if this is their first contribution credited in release notes or GitHub suggests them.
- Verify with git before listing someone, for example: `git log --author="<name-or-email>" --reverse --format=%H | head -1`; confirm that commit is after `<prev-tag>`.
- Format: `- [@username](https://github.com/username) made their first contribution in PR [#NNN](https://github.com/ilius/pyglossary/pull/NNN)`.
- Omit the section entirely if there are no first-time contributors in this release.
