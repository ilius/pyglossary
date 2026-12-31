## DICT.org dictfmt source file

<!--
This document is generated from source code. Do NOT edit.
To update, modify plugins/dict_org_source/__init__.py file, then run ./scripts/gen
-->

### General Information

| Attribute | Value |
| --------- | ----- |
| Name | DictOrgSource |
| snake_case_name | dict_org_source |
| Description | DICT.org dictfmt source file |
| Extensions | `.dtxt` |
| Read support | Yes |
| Write support | Yes |
| Single-file | Yes |
| Kind | 📝 text |
| Sort-on-write | No (by default) |
| Sort key | (`headword_lower`) |
| Wiki | [DICT](https://en.wikipedia.org/wiki/DICT) |
| Website | [@cheusov/dictd](https://github.com/cheusov/dictd) |

### Read options

| Name | Default | Type | Comment |
| ---- | ------- | ---- | ------- |
| encoding | `utf-8` | str | Encoding/charset |
| term_sep | `|` | str | separator for headword and alternates |

### Write options

| Name | Default | Type | Comment |
| ---- | ------- | ---- | ------- |
| encoding | `utf-8` | str | Encoding/charset |
| term_sep | `|` | str | separator for headword and alternates |
| remove_html_all | `True` | bool | Remove all HTML tags |

### Encoding

The file is decoded with the `encoding` read option (default `utf-8`).
A byte order mark (BOM) at the beginning of the file is ignored.

### Commands

Pass the same separator to PyGlossary (`term_sep`) and `dictfmt`
(`--headword-separator`). `--break-headwords` is optional and writes alternate
headwords on separate lines in the `.dict` file.

`dictfmt -j` reads colon-delimited `.dtxt` source files. `dictfmt -t` is for
[dictunformat output](../p/dictunformat.md); see that format's documentation.

#### Separator `|` (default)

Build a DICT.org database from a `.dtxt` source file with the official
`dictfmt` command:

```sh
dictfmt -j --utf8 --headword-separator '|' --break-headwords \
  -s "My Dictionary" mydict < mydict.dtxt
```

Read a `.dtxt` file with PyGlossary:

```sh
pyglossary mydict.dtxt mydict.txt --json-read-options='{"term_sep": "|"}'
```

Write a `.dtxt` file with PyGlossary:

```sh
pyglossary mydict.txt mydict.dtxt --json-write-options='{"term_sep": "|"}'
```

#### Separator `;   `

Build a DICT.org database from a `.dtxt` source file with the official
`dictfmt` command:

```sh
dictfmt -j --utf8 --headword-separator ';   ' --break-headwords \
  -s "My Dictionary" mydict < mydict.dtxt
```

Read a `.dtxt` file with PyGlossary:

```sh
pyglossary mydict.dtxt mydict.txt --json-read-options='{"term_sep": ";   "}'
```

Write a `.dtxt` file with PyGlossary:

```sh
pyglossary mydict.txt mydict.dtxt --json-write-options='{"term_sep": ";   "}'
```

### Dictionary Applications/Tools

| Name & Website | Source code | License | Platforms | Language |
| -------------- | ----------- | ------- | --------- | -------- |
| [dictfmt](https://linux.die.net/man/1/dictfmt) | ― | GPL | Linux |  |

### Related Formats

- [DICT.org file format (.index)](./dict_org.md)
- [dictunformat output file](./dictunformat.md)
