<!--
This document is generated from source code. Do NOT edit.
To update, modify pyglossary/entry_filters.py, then run ./scripts/gen
-->

## Entry Filters

| Name | Default Enabled | Command Flags | Description |
| ---------------------------- | --------------- | -------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| `trim_whitespaces` | Yes |  | Remove leading/trailing whitespaces from term(s) and definition |
| `skip_empty_term` | Yes |  | Skip entries with empty terms |
| `skip_resources` | No | `--skip-resources` | Skip resources/data files |
| `utf8_check` | No | `--utf8-check`<br/>`--no-utf8-check` | Fix Unicode in term(s) and definition |
| `lower` | No | `--lower`<br/>`--no-lower` | Lowercase term(s) |
| `skip_duplicate_headword` | No | `--skip-duplicate-headword` | Skip entries with a duplicate headword (first term) |
| `skip_term_regex` | No | `--skip-term-regex` | Skip entries with any term matching regexp |
| `trim_arabic_diacritics` | No | `--trim-arabic-diacritics` | Trim Arabic diacritics from headword (first term) |
| `rtl` | No | `--rtl` | Make definition right-to-left |
| `remove_html_all` | No | `--remove-html-all` | Remove all HTML tags (not their contents) from definition |
| `remove_html` | No | `--remove-html` | Remove given comma-separated HTML tags (not their contents) from definition |
| `extract_inline_html_images` | No | `--extract-inline-html-images`<br/>`--no-extract-inline-html-images` | Extract inline images (base64 and SVG) from HTML definitions |
| `normalize_html` | No | `--normalize-html` | Normalize HTML tags in definition (WIP) |
| `unescape_word_links` | No | `--unescape-word-links` | Unescape term/entry links |
| `lang` | Yes |  | Apply language-specific cleanup/fixes |
| `skip_empty_defi` | Yes |  | Skip entries with empty definition |
| `remove_empty_dup_alt_terms` | Yes |  | Remove empty and duplicate alternate terms |
| `prevent_duplicate_terms` | No | `--prevent-duplicate-terms` | Rename first term of entries whose term list repeats an earlier one, e.g. word (2) |
| `strip_full_html` | No |  | Replace a full HTML document with its body |
| `md_to_html` | No |  | Treat plaintext definitions as markdown and convert them to HTML |
| `max_memory_usage` | No |  | Show max memory usage |
