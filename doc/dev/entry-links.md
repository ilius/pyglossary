# Switch internal entry links from `bword://` to MDict-style `entry://`

Status: **proposal, reserved for 6.0.0** (not for a 5.x release).

## Summary

PyGlossary currently uses `bword://` as its canonical internal cross-reference
scheme when a definition links to another headword. `bword://` is a Babylon
convention. This proposal replaces the canonical scheme with MDict's
`entry://`, using MDict's encoding (percent-encoded UTF-8 target, `#` separates
the fragment), while keeping `bword://` accepted as a legacy alias forever.

This is a user-visible output change for formats that store definitions as text
or HTML (Tabfile, CSV, JSON, and others), so it is a breaking change even though
`bword://` was never part of those formats' documented specs. It is therefore
reserved for the 6.0.0 major release.

Locked decisions from the design discussion:

- Canonical scheme: `entry://`.
- Encoding: percent-encoded UTF-8 target; `#` is the fragment separator.
- Legacy `bword://`: accepted on input, mapped on output for native formats forever, no deprecation warning.
- `info` plugin: rename `bword_count` to `entry_link_count`.

## Motivation

- `bword://` is a Babylon-private convention. It is not a registered URI scheme
  and not understood by most dictionary tools.
- `entry://` is the de facto MDict internal link scheme. MDict and other MDX
  consumers understand it. GoldenDict/GoldenDict-NG understand both schemes,
  but per format: `entry://` in MDict and `bword://` in Babylon/StarDict.
- PyGlossary now has an MDict reader, and this branch adds an MDict writer.
  Making `entry://` the canonical form makes MDX round-trips natural and removes
  a Babylon-specific assumption from the core pipeline.
- Parts of the tree already use `entry://` as the canonical form, notably the
  Wudict Markdown reader (`pyglossary/plugins/wudict_md/wumd.py`), so this
  proposal aligns the rest of the code base with an existing precedent.

## Canonical format

```
entry://<percent-encoded-utf8-headword>[#<percent-encoded-fragment>]
```

- Keep the two-slash MDict form (`entry://word`), not the strictly RFC 3986
  path form (`entry:///word`). MDict treats the part after `entry://` as an
  opaque target, not as a real authority, so the two-slash form is the
  interoperable one.
- The target is UTF-8 percent-encoded. Spaces become `%20`; non-ASCII bytes
  become `%XX` sequences.
- `#` separates the target from a fragment/anchor. A literal `#` in a headword
  must be encoded as `%23`.
- `+` is not a space. Use `unquote`, not `unquote_plus`.
- Decoding is tolerant:
  - Accept raw Unicode targets produced by older Babylon-style content.
  - Leave malformed `%` sequences untouched instead of replacing them with
    replacement characters.
  - Do not decode the scheme itself, only the target.
- **Idempotent normalization & double-encoding prevention:** Normalization
  functions must decode inputs fully (`unquote`) before re-encoding (`quote`)
  to prevent accidental double-encoding (e.g., `entry://foo%20bar` ->
  `entry://foo%20bar`, not `entry://foo%2520bar`).
- **Robust fragment parsing & literal hash handling:** Distinguish between
  fragment delimiters (`#`) and literal hash characters in headwords (which must
  be percent-encoded as `%23`). Fragment splitting should correctly isolate
  the target path from anchor fragments.
- **Graceful handling of non-URI percent signs:** Text containing literal `%`
  characters (e.g., `100% match`) must be preserved safely without raising
  exceptions or corrupting text.
- `entry://` is opaque to generic URI parsers; it is resolved by the dictionary
  application, not by a browser URL handler.

## Design

### Shared helper

Add one shared module (for example `pyglossary/utils/link_utils.py`) so plugins
do not import each other:

- `ENTRY_SCHEME = "entry://"` and `LEGACY_SCHEME = "bword://"`
- `make_entry_link(target, fragment=None)` — build the canonical encoded link.
- `is_entry_link(href)` — true for either scheme.
- `entry_link_target(href)` — strip either scheme and decode tolerantly.
- `normalize_entry_links(defi)` — rewrite `bword://` to `entry://` and normalize
  the target encoding idempotently (`quote(unquote(...))`). When case filters
  like `--lower` are applied, case normalization should run on the decoded
  Unicode target before re-encoding.
- `map_entry_links(defi, scheme, encode=...)` — used by writers that need a
  native representation (Babylon raw `bword://`, MDict encoded `entry://`, or
  scheme-stripped output).

### Readers

Readers that create internal links emit canonical `entry://` (encoded):

- ABBYY Lingvo DSL
- EDICT2
- JMDict
- JMnedict
- Wiktextract
- dict.cc
- dict.org
- Almaany
- FreeDict
- AppleDict / AppleDictBin
- Aard2 (slob)
- ZIM
- Octopus MDict (currently rewrites `entry://` and `d:`/`x:` to `bword://`;
  it must keep `entry://` and convert `d:`/`x:` to `entry://`)
- XDXF transforms and `xdxf.xsl`

Generic readers of plain-text/JSON formats (Tabfile, CSV, and analogous
readers) normalize any `bword://` they encounter in definitions to `entry://`.
This is what makes old glossaries enter the pipeline in canonical form.

Wudict Markdown already canonicalizes to `entry://`; it keeps its `bword:`
fallback.

### Writers

Writers that have a native internal-link form map the canonical link to it:

| Format | Native form |
| --- | --- |
| Octopus MDict | `entry://` + percent-encoded UTF-8 (identical to canonical) |
| Babylon BGL | `bword://` + raw, unencoded target (see Babylon note below) |
| StarDict | `bword://` + raw target (StarDict 3, SilverDict and GoldenDict-ng's StarDict parser need it; AyanDict supports `entry://`) |
| AppleDict / AppleDictBin | strip the scheme and use the bare target |
| Aard2 (slob) | strip the scheme and rely on relative links |
| ZIM | convert to ZIM paths |
| HtmlDir | convert to in-page `#anchor` links |

Writers that just preserve definition text (Tabfile, CSV, JSON, and the rest of
the pass-through formats) do **not** convert `entry://` back to `bword://`.
They write the canonical form they receive.

### Babylon note

Babylon BGL content uses raw, unencoded targets. Real Babylon data contains
links such as `bword://ABO system` (literal space) and even raw spaces in
`file://` URLs; the BGL reader contains no percent-decoding, and the Babylon
application appears to match the text after `bword://` literally. Therefore the
BGL writer must decode the target and emit `bword://` with raw text, not the
percent-encoded `entry://` form:

```
internal canonical:  entry://ABO%20system
written to BGL:      bword://ABO system
```

This keeps BGL output usable by Babylon while the rest of the pipeline uses
`entry://`.

## Breaking behavior and implications

### Before/after

```
before: <a href="bword://ABO system">ABO system</a>
after:  <a href="entry://ABO%20system">ABO system</a>
```

### What breaks

- **Plain/definition-preserving output changes.** A glossary read from a
  Tabfile/CSV/JSON that contains `bword://` and written back to the same format
  now contains `entry://`. The bytes differ even though the formats never
  specified `bword://`. Scripts, regexes, diff/golden tests, and downstream
  importers that match the old string break.
- **External consumers.** Any tool that consumes PyGlossary-generated
  definitions and expects `bword://` must be updated or use a format-specific
  writer. GoldenDict/GoldenDict-NG understand both schemes, but per format:
  `entry://` in MDict and `bword://` in Babylon/StarDict. Babylon, the original
  StarDict 3, SilverDict's StarDict reader, and GoldenDict-ng's StarDict parser
  need `bword://` and do not follow `entry://`; some custom scripts only know
  `bword://`. Native-scheme writers therefore map back to `bword://` where
  needed (see the StarDict-family note below). AyanDict handles both `bword://`
  and `entry://`.
- **`info` schema.** `bword_count` becomes `entry_link_count` in the generated
  `info` output. Consumers of the info JSON break.
- **Tests and fixtures.** Expected outputs across the suite change, including
  the fixture `.info` file, so many checksums and golden files are regenerated.
- **No break for reading.** New PyGlossary accepts old `bword://`; old
  PyGlossary that already tolerates `entry://` (MDict reader, GoldenDict-style
  consumers) accepts new files. The break is at the written-output boundary,
  not at the read boundary.

Because it changes output representation and the info schema, this belongs in a
major release: **6.0.0**.

## Affected formats

### Formats with explicit internal-link code

These need a code change and/or its output changes directly.

| Format | Main files | Current behavior | After change |
| --- | --- | --- | --- |
| ABBYY Lingvo DSL | `plugins/dsl/lex.py` | reader emits `bword://` | emits `entry://` |
| EDICT2 | `plugins/edict2/conv.py` | reader emits `bword://` | emits `entry://` |
| JMDict | `plugins/jmdict/reader.py` | reader emits `bword://` | emits `entry://` |
| JMnedict | `plugins/jmnedict/reader.py` | reader emits `bword://` | emits `entry://` |
| Wiktextract | `plugins/wiktextract/reader.py` | reader emits `bword://` | emits `entry://` |
| dict.cc | `plugins/dict_cc/reader.py` | reader emits `bword://` | emits `entry://` |
| dict.org | `plugins/dict_org/reader.py` | reader emits `bword://` | emits `entry://` |
| Almaany | `plugins/almaany/reader.py` | reader emits `bword://` | emits `entry://` |
| FreeDict | `plugins/freedict/formatter.py`, `html_formatter.py`, `xdxf_formatter.py` | emits `bword://` | emits `entry://` |
| Wudict Markdown | `plugins/wudict_md/wumd.py` | already canonicalizes to `entry://` | keep, keep `bword:` fallback |
| AppleDict | `plugins/appledict/reader.py`, `_content.py` | reader emits, writer strips `bword://` | emit/accept `entry://` |
| AppleDictBin | `plugins/appledict_bin/reader.py`, `writer/_content.py` | reader emits, writer strips `bword://` | emit/accept `entry://` |
| Aard2 (slob) | `plugins/aard2_slob/reader.py`, `writer.py` | reader adds, writer strips `bword://` | emit/strip `entry://` |
| ZIM | `plugins/zim/reader.py`, `writer.py` | reader emits; writer maps to paths | accept `entry://`; map both |
| Octopus MDict | `plugins/octopus_mdict/reader.py`; writer on the `mdx-writer` branch | reader rewrites to `bword://`; writer emits `entry://` | reader keeps `entry://` and percent-decodes |
| XDXF / XDXF CSS | `pyglossary/xdxf/py_transform.py`, `css_js_transform.py`, `xdxf.xsl` | emits `bword://` | emits `entry://` |
| HtmlDir | `plugins/html_dir/writer.py` | maps `bword://` to `#anchor` | map `entry://` to `#anchor` |
| Babylon BGL | `plugins/babylon_bgl/reader.py`, `writer.py` | pass-through only | reader normalizes; writer maps to raw `bword://` |
| StarDict | `plugins/stardict/writer.py`, `stardict_merge_syns/writer.py` | pass-through | writer maps to raw `bword://` (StarDict 3, SilverDict, GoldenDict-ng) |
| Info | `pyglossary/info_writer.py` | `bword_count` | `entry_link_count` |
| Core filters | `pyglossary/entry_filters.py` (`lower`, `unescape_word_links`) | matches `bword://` | match either scheme |

### Pass-through formats whose output bytes change

These do not have an internal-link scheme of their own. They carry definition
text/HTML verbatim, so a `bword://` read from an old file becomes `entry://` in
new output. No scheme mapping is added to them.

- Tabfile (`.txt`)
- CSV
- JSON
- DiktJson
- StarDict textual XML (the main StarDict and merge-syns writers map to
  `bword://`; see below)
- Gettext PO
- SQL
- Lingoes (LDF)
- PocketBook SDIC
- QuickDic6
- DictionaryForMIDs
- Kobo / Kobo dictfile
- EPUB2
- MOBI
- Yomichan

Any other writer that copies `entry.defi` into its output inherits the same
change. The list above is the current set; the general rule is "definition
carrier without a native scheme".

### StarDict-family applications

StarDict's `.dict` payload is opaque HTML; the format specification itself
defines no internal link scheme. Behavior therefore depends on the application:

- **Original StarDict 3** handles `bword://` (and its own `query://`) in
  `AppCore::on_link_click` (`dict/src/stardict.cpp:187-197`): it strips the
  scheme and sets the search text. Any other scheme is passed to `show_url`, so
  `entry://` is not followed as a word link.
- **AyanDict** handles `bword://` and `entry://` explicitly:
  - `pkg/articleview/article_view.go` routes `bword` and `entry` schemes to
    `view.owner.Query(term)`.
  - `pkg/dictmgr/article.go` and `word_link.go` strip the `bword://` or `entry://`
    prefix, percent-decode the target, and HTML-unescape (the `FixWordLink`
    flag), working around Qt problems with spaces and escaped Unicode.
- **SilverDict** handles `bword://` for StarDict dictionaries and `entry://`
  for MDict dictionaries:
  - Its StarDict HTML cleaner rewrites `href="bword://..."` to its lookup URL
    (`server/app/dicts/stardict/html_cleaner.py:17,39`), and its XDXF-to-HTML
    transform emits `bword://`
    (`server/app/dicts/stardict/xdxf_transform.py:265`).
  - Its MDict HTML cleaner rewrites `entry://` to its lookup URL
    (`server/app/dicts/mdict/html_cleaner.py:108-136`).
  - It does not rewrite `entry://` for StarDict dictionaries.
- **GoldenDict and GoldenDict-NG** use their MDict reader for `entry://` and
  their Babylon/StarDict readers for `bword://`. Their StarDict parser matches
  an optional `bword://` prefix and only rewrites hrefs that contain no colon
  (`goldendict-ng/src/dict/stardict.cc:455-478`), so `entry://` in a StarDict
  dictionary is not turned into a word link.
- **Other StarDict-compatible readers** (QStarDict, KOReader, sdcv, mobile
  forks) vary; sdcv and some renderers do not follow dictionary links at all.

Original StarDict 3's word-link handling (`dict/src/stardict.cpp:189-197`):

```cpp
if (g_str_has_prefix(link.c_str(), "query://")) {
	oTopWin.SetText(link.c_str() + sizeof("query://") -1);
} else if (g_str_has_prefix(link.c_str(), "bword://")) {
	oTopWin.SetText(link.c_str() + sizeof("bword://") -1);
} else {
	show_url(link.c_str());
}
```

Consequences for this proposal:

- The original StarDict 3 app **does** need `bword://`; it is the only scheme it
  turns into a word lookup. StarDict 3, SilverDict, and GoldenDict-ng's
  StarDict parser all expect `bword://` in StarDict dictionaries, so the
  StarDict writer (and merge-syns writer) must map canonical `entry://` back to
  raw `bword://`. Output remains `bword://`; these readers still work.
- AyanDict has been updated to accept `entry://` as well (routing scheme `entry`
  through the same `Query` path as `bword` and supporting `entry://` in
  `FixWordLink` handling). Once that is done, AyanDict is no longer a reason to
  keep the mapping; the StarDict-format readers still are.
- If the project decides the original StarDict 3 app is no longer a target, the
  mapping can still only be dropped once SilverDict and GoldenDict-ng's StarDict
  parsers accept `entry://` (or those formats are re-tested and found not to
  matter).
- Only the StarDict textual XML writer stays a pass-through.
- Before 6.0.0, verify StarDict output in StarDict 3, AyanDict,
  and GoldenDict/GoldenDict-NG.

### Tests and fixtures

Tests that hardcode `bword://` or consume affected fixtures must be updated:

- `tests/dsl_glos_test.py`
- `tests/xdxf_transform_test.py`
- `tests/zim_glos_test.py`
- `tests/edict2_test.py`
- `tests/octopus_mdict_glos_test.py`
- `tests/freedict_glos_test.py`
- `tests/wudict_md_glos_test.py`
- `tests/jmdict_glos_test.py`
- fixture data such as `tests/data/100-en-fa.txt`,
  `tests/data/100-cyber_lexicon_en-es-v5.txt`,
  `tests/data/14-en-en-md.txt`, `tests/data/92-en-en-html*.txt`,
  `tests/data/100-ja-en.txt`, `tests/data/9-en-en-zim.zim.txt`,
  `tests/data/6-en-en-appledict.txt`, `tests/data/14-en-en.tei`, and the
  `tests/data/100-en-fa-v2.info` key.

Docs to update: `doc/freedict/tei-support.md`,
`pyglossary/plugins/freedict/README.md`, and the 6.0.0 release notes.

## Other options considered

| Option | Pros | Cons | Verdict |
| --- | --- | --- | --- |
| Keep `bword://` | No break; already works | Babylon-private; not interoperable; no MDict alignment | Rejected |
| `query://` (StarDict 3) | StarDict 3 treats it exactly like `bword://` | StarDict-3-only; AyanDict, SilverDict and GoldenDict-ng do not handle it; narrower than `bword://` | Rejected |
| `entry://` MDict format | De facto dictionary standard; MDict/GoldenDict support; natural MDX round-trip | Output changes; Babylon needs a mapping; unregistered scheme | **Chosen** |
| `x-dictionary:` / `x-dictionary:d:` (Apple Dictionary) | Native to Apple Dictionary | Apple-private, undocumented, no interoperability; `x-` prefix discouraged by RFC 6648 | Rejected |
| `dictionary://` or `glossary://` | Clear ownership; readable | Still an unregistered custom scheme; no ecosystem support; rename churn | Rejected |
| `tag:` URI (RFC 4151) | Formally standard, no registry needed, globally unique | Verbose; ugly in content; no dictionary format uses it; whole target must be encoded | Rejected |
| `urn:` (RFC 8141) | Standard; idiomatic URN syntax | Requires a registered NID for correctness; verbose; no dictionary ecosystem support | Rejected |
| Relative/query URLs (`#word`, `?word=`) | Browser-native RFC 3986 | Layout-dependent; collides with real fragments; ambiguous for words containing `#`/`?`; not portable across formats | Rejected as canonical; writers already map to paths/anchors |
| `entry:///word` (strict RFC 3986 path) | Treats word as a path, empty authority | Not what MDict writes; breaks MDict compatibility | Rejected |
| Raw Unicode `entry://word` | Simple output | Invalid/ambiguous for spaces, `#`, non-ASCII under URI rules; not MDict's percent-encoded convention | Rejected |
| `entry:@word` (Wudict variant) | Existing in Wudict Markdown | Wudict-specific; not MDict; adds a third convention | Rejected globally |

## Rollout plan

1. Add the shared helper module and unit tests for encoding/decoding/normalizing.
2. Move all readers to emit canonical `entry://`; add `bword://` normalization to
   Tabfile/CSV and analogous plain readers.
3. Update writers that have native schemes:
   - Babylon BGL: map to raw `bword://`.
   - StarDict / merge-syns: map to raw `bword://` for original StarDict 3.
   - MDict: keep encoded `entry://`.
   - AppleDict, AppleDictBin, Aard2, ZIM, HtmlDir: accept both and map.
4. Update core filters (`lower`, `unescape_word_links`) and `info` output.
5. Regenerate fixtures and checksums; run the affected plugin tests.
6. Update plugin docs and the 6.0.0 release notes under
   "Compatibility changes": canonical scheme is now `entry://`, `bword://` is
   still accepted, the `info` key is now `entry_link_count`, and old BGL/MDX content
   round-trips through a per-format mapping.
7. AyanDict (external repo) updated to accept `entry://` alongside
   `bword://`.
