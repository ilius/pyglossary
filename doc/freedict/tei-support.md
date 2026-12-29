# FreeDict TEI support

This page describes the TEI structure that the PyGlossary FreeDict reader
understands and how each part is rendered for the `defi_format` outputs HTML
(`h`, the default), Markdown (`m`) and XDXF (`x`).

The reader accepts FreeDict `.tei` files, compressed or not, and resolves
`xi:include` elements relative to the including file. It parses one glossary
entry per TEI `<entry>`; the entry's headwords become the glossary keywords and
the formatted definition becomes the entry definition.

## Supported TEI structure

The namespace is `http://www.tei-c.org/ns/1.0`. Elements outside the structure
below are ignored or logged; text that can be kept is usually kept as a note.

```text
<TEI>
  <teiHeader>                        metadata (see below)
  <text xml:lang="...">
    <body>
      <xi:include href="..."/>       resolved in place
      <entry>                        one glossary entry
        <form>                       keyword form
          <orth>                     headword
          <pron>                     pronunciation
          <usg>, <lbl>               entry-level tag
          <gramGrp>                  entry-level grammar
        </form>
        <form type="infl">           inflected form; extra keyword
          <orth>
        </form>
        <usg>, <lbl>                 entry-level tag
        <gramGrp>                    entry-level grammar
        <sense>                      sense (may contain nested <sense>)
          <gramGrp>
          <def>                      definition
          <cit type="trans">         translation citation
          <cit type="example">       example citation
          <cit type="idiom">         treated as a translation citation
          <cit type="abbrev">        kept as a note
          <note>
          <ref>, <xr>                related / cross-reference
          <usg>, <lbl>               sense-level tag
          <lang>                     language note
        </sense>
      </entry>
    </body>
  </text>
</TEI>
```

### Entry-level elements

| Element | Interpretation |
| ------- | -------------- |
| `form/orth` | Headword. Every `orth` under an `entry` form is a keyword. |
| `form[type="infl"]/orth` | Inflected form. Added as an extra keyword after the headwords. |
| `form/pron` | Pronunciation; leading and trailing `/` are stripped. |
| `entry/usg`, `entry/form/usg` | Usage badge before the grammar and senses. |
| `entry/lbl`, `entry/form/lbl` | Label badge before the grammar and senses. Empty labels are skipped. |
| `entry/gramGrp`, `entry/form/gramGrp` | Grammar group rendered on its own line. |
| `entry/sense` | One sense. Nested senses become sub-senses. |

### Grammar elements

A `<gramGrp>` is flattened to a comma-separated list of words. The recognized
children are `pos`, `gen`, `num`, `number`, `subc`, `gram`, `note` and
`colloc`. `pos`, `gen`, `num`, `number` and `subc` values are normalized through
these mappings:

| Element | Values |
| ------- | ------ |
| `pos` | `n` → noun, `v` → verb, `pn`/`pron` → pronoun, `prep` → preposition, `conj` → conjunction, `adj` → adjective, `adv` → adverb |
| `gen` | `m`/`masc` → male, `f`/`fem` → female, `n`/`neut` → neutral |
| `num`, `number` | `sg`/`sing` → singular, `pl` → plural |
| `subc` | `t` → transitive, `i` → intransitive |

A `<gram type="pos">`, `<gram type="gen">`, and so on use the same mappings as
the element of that name. The separator between parts is detected from the
writing system of the first part when `auto_comma` is enabled, otherwise the
`comma` option is used.

### Sense elements

| Element | Interpretation |
| ------- | -------------- |
| `def` | Definition. Inline `ref`, `br`, `p`, `div` and `span` inside it are kept; adjacent text is merged and whitespace is collapsed. |
| `cit[type="trans"]` | Translation citation; quotes become translation blocks. The default `cit` type is `trans`. |
| `cit[type="example"]` | Example citation; quotes are rendered as examples and notes follow them. |
| `cit[type="idiom"]` | Currently treated as a translation citation. |
| `cit[type="abbrev"]` / `ambiguous` | A `cit` whose type is `abbrev` or `abbreviation` is kept as a note. |
| `note` | Note below the definition. `type="pos"` and `type="gram"` are grammar words; other known types (such as `usage`, `hint`, `status`, `editor`, `dom`, `infl`, `obj`, `lbl`, `gloss`, `idarex`, `sense`, `stagr`, `stagk`, `def`) are kept as notes. |
| `usg`, `lbl` | Usage or label badge. Their text is whitespace-normalized. |
| `ref` | Written as "Related: ..." after translations. |
| `xr` | Cross-reference block, written after related references. |
| `lang` | Language note; rendered as `Language: text` when a language name is known, otherwise by `orig`. |
| `sense` | Sub-sense, written after the parent sense's own content. |

### Citations

A translation `<cit>` is split into quote blocks plus a rest sense:

- `<quote>` becomes a translation block. Multiple quotes form an ordered list.
- `<usg>` and `<lbl>` before the first quote are attached to that first block.
- `<gramGrp>`, `<pos>`, `<gen>`, `<number>`, `<num>` and `<subc>` become grammar
  content of the rest sense.
- `<note>` becomes a note of the rest sense.
- A nested `<cit>` keeps its own quotes and tags. An `abbrev`/`abbreviation`
  nested citation contributes its `<orth>` text as a label.
- Unknown elements are logged; their text is kept as a note when possible.
- Loose text directly inside a `<cit>` is logged and kept as a block.

An example `<cit>` uses the same `usg`/`lbl` tags on its first quote, renders
each quote, then its notes, then recursively renders nested example citations.

## Rendering behavior

Order is fixed by the layout layer; formatters only map the resulting neutral
nodes. For an entry the order is:

1. Headword titles (only with `term_title`).
2. Pronunciation, then a line break.
3. Entry-level usage and label badges.
4. Entry-level grammar groups, one line each.
5. Senses (or an ordered list when there is more than one).

For a sense the order is:

1. Grammar groups (except for the top-level sense, handled before this).
2. `lang` notes.
3. Definitions (pending usage/label badges are written first).
4. Grammar words from `note type="pos"`/`type="gram"`.
5. Notes.
6. Translation citations; only the first citation takes the pending usage
   badge so the badge shares its line.
7. Remaining pending usage/label badges.
8. Related `ref` links, then `xr` blocks.
9. Example citations.
10. Sub-senses.

A single item is written inline; two or more items become a list.

| Neutral node | HTML (`h`) | Markdown (`m`) | XDXF (`x`) |
| ------------ | ---------- | -------------- | ---------- |
| Text | written as-is | written as-is, non-breaking spaces become spaces | XML-escaped |
| Line break | `<br>` | newline | `<br/>` |
| Link with target | `<a href>`; `entry://` links get `class="kref"`, other schemes get `class="external"` | `[text](url)` | `<kref k="...">` for `entry://`, otherwise `<iref href="...">` |
| Link without target | `entry://` + link text | `entry://` + link text | `entry://` + link text |
| Usage/label badge | `<span class="usage|label">[text]</span>` with a colored background; `tag_brackets = False` uses non-breaking spaces instead of brackets | `**[text]**` | `<c class="usage|label" c="color">[text]</c>`; `tag_brackets = False` uses non-breaking spaces instead of brackets |
| Grammar word | `<font class="grammar">text</font>` | `*text*` | `<gr>text</gr>` |
| Definition | `<span class="def">...</span>` | transparent span | `<span class="def">...</span>` |
| Note | `<div class="note">...</div>` | block in order | `<div class="note">...</div>` |
| Translation | `<div class="trans">...</div>` | block in order | `<div class="trans">...</div>` |
| Related | `<div class="related">Related: ...</div>` | plain text | `<div class="related">...</div>` |
| Cross-reference | `<div class="xref">...</div>` | plain text | `<div class="xref">...</div>` |
| List | `<ol>`/`<ul>` with `<li>` | numbered or `-` list with tabs | nested `<def>` elements |
| Example | `<div class="example" style="padding: ...">` | blockquote (`> ...`) | `<ex>...</ex>` |
| Pronunciation | `/` colored font `/`, then `<br>` | `/pron/`, then newline | `<tr>...</tr>` |
| Title | glossary title tag (or plain text), then `<br>` | `**bold**`, `## heading`, or plain text | `<b>`, `<big>` or plain text, then `<br/>` |
| Inline `<p>` | `<p>` | blank lines around the content | `<p>` |
| Inline `<div>` | `<div>` | transparent, except `example` and `dir="rtl"` | `<div>` |
| Inline `<span>` | `<span>` | transparent unless its class ends in `tag` | `<span>` for known inline tags |

The HTML formatter wraps the whole definition in an outer `<div>`. Markdown and
XDXF do not add a wrapper. The Markdown formatter also trims trailing spaces and
collapses more than two consecutive newlines.

### Colors and spacing

The HTML and XDXF tag rendering uses `usage_color` and `label_color`, and the
HTML pronunciation and grammar use `pron_color` and `gram_color`. The HTML
example block uses `example_padding` (in pixels) as vertical padding. Markdown
ignores the color options.

The `tag_brackets` option controls the brackets around usage/label tags in HTML
and XDXF output. It defaults to `True` (for example `[US informal]`); setting it
to `False` replaces the brackets with non-breaking spaces inside the colored background
(` US informal `). Markdown output is not affected and always keeps the
brackets.

## Metadata

The TEI header is applied to the glossary:

| Glossary info | Source |
| ------------- | ------ |
| `name` | first `<title>` |
| `edition` | first `<edition>` |
| `copyright` | paragraphs under `availability//p`, with `<ref>` converted to an HTML link |
| `publisher` | first `<publisher>` |
| `creationTime` | `publicationStmt/date` |
| `description` | paragraphs under `sourceDesc` and `projectDesc`, with `<ref>` converted to an HTML link |
| `website` | `Home: <ref|ptr target="...">` entries removed from the description |
| `input_file_size` | size of the top-level input file |
| `definition_has_headwords` | set when `term_title` is enabled |

An `<extent>` ending in ` headwords` supplies the entry count used for progress
reporting.

## Unknown and unsupported content

- Unknown elements in a `<sense>`, unknown citation types and unknown note types
  are logged. Citation and note content is kept where possible.
- Unknown children of `<gramGrp>` are logged; their text is still used.
- An empty `<ref>` (no target and no text) is skipped.
- XML comments and processing instructions are ignored.
- A missing `xi:include` target is logged and skipped; an include cycle is
  detected by real path and skipped.
- A missing `extent` or a non-seekable input disables the corresponding progress
  reporting with a warning.

See also the [FreeDict plugin architecture](../../pyglossary/plugins/freedict/README.md)
for the parser/layout/formatter pipeline.
