## dictunformat output file

<!--
This document is generated from source code. Do NOT edit.
To update, modify plugins/dictunformat/__init__.py file, then run ./scripts/gen
-->

### General Information

| Attribute | Value |
| --------- | ----- |
| Name | Dictunformat |
| snake_case_name | dictunformat |
| Description | dictunformat output file |
| Extensions | `.dictunformat` |
| Read support | Yes |
| Write support | No |
| Single-file | Yes |
| Kind | 📝 text |
| Wiki | [Dictd](https://directory.fsf.org/wiki/Dictd) |
| Website | [dictd/dictunformat.1.in - @cheusov/dictd](https://github.com/cheusov/dictd/blob/master/dictunformat.1.in) |

### Read options

| Name | Default | Type | Comment |
| ---- | ------- | ---- | ------- |
| encoding | `utf-8` | str | Encoding/charset |
| headword_separator | `;   ` | str | separator for headword and alternates |

### Encoding

The file is decoded with the `encoding` read option (default `utf-8`).
A byte order mark (BOM) at the beginning of the file is ignored.

### Commands

The official `dictunformat` command writes a `.dictunformat` file from an
`.index` file and its dictionary database on stdin:

```sh
dictunformat --headword-separator ';   ' mydict.index \
  < mydict.dict > mydict.dictunformat
```

The official `dictfmt -t` command reads that file and creates a DICT.org
database. Pass matching `--headword-separator` for alternate headwords:

```sh
dictfmt -t --utf8 --headword-separator ';   ' \
  -s "My Dictionary" mydict < mydict.dictunformat
```

Read a `.dictunformat` file with PyGlossary, matching the separator with the
`headword_separator` option (default `;   `):

```sh
pyglossary mydict.dictunformat mydict.txt \
  --json-read-options='{"headword_separator": ";   "}'
```

### Dictionary Applications/Tools

| Name & Website | Source code | License | Platforms | Language |
| -------------- | ----------- | ------- | --------- | -------- |
| [dictunformat](https://linux.die.net/man/1/dictunformat) | ― | GPL | Linux |  |

### Related Formats

- [DICT.org file format (.index)](./dict_org.md)
- [DICT.org dictfmt source file](./dict_org_source.md)
