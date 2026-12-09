## CSV (.csv)

<!--
This document is generated from source code. Do NOT edit.
To update, modify plugins/csv/__init__.py file, then run ./scripts/gen
-->

### General Information

| Attribute | Value |
| --------- | ----- |
| Name | Csv |
| snake_case_name | csv |
| Description | CSV (.csv) |
| Extensions | `.csv` |
| Read support | Yes |
| Write support | Yes |
| Single-file | Yes |
| Kind | 📝 text |
| Sort-on-write | No (by default) |
| Sort key | (`headword_lower`) |
| Wiki | [Comma-separated values](https://en.wikipedia.org/wiki/Comma-separated_values) |
| Website | ― |

### Read options

| Name | Default | Type | Comment |
| ---- | ------- | ---- | ------- |
| encoding | `utf-8` | str | Encoding/charset |
| newline | `\n` | str | Newline string |
| delimiter | `,` | str | Column delimiter |
| defi_format | `False` | bool | enable defiFormat column (m/h/x) |

### Write options

| Name | Default | Type | Comment |
| ---- | ------- | ---- | ------- |
| encoding | `utf-8` | str | Encoding/charset |
| newline | `\n` | str | Newline string |
| resources | `True` | bool | Enable resources / data files |
| delimiter | `,` | str | Column delimiter |
| add_defi_format | `False` | bool | enable defiFormat column (m/h/x) |
| enable_info | `True` | bool | Enable glossary info / metedata |
| term_title | `False` | bool | add headwords title to beginning of definition |

### Encoding

The file is decoded with the `encoding` read option (default `utf-8`).
A byte order mark (BOM) at the beginning of the file is ignored.

### Columns / file structure

Our supported CSV files consists of these columns:

- Main term (headword)
- Definition / translation / article
- Definition format (`m`/`h`/`x`/`b`, with `defi_format`/`add_defi_format`)
- Comma-separated alternative terms (optional) (needs to be quoted for multiple terms)

Inside the alternative terms column, a comma is escaped as `\,` and a
backslash as `\\`. Any other backslash is kept as-is.

For example, with default `delimiter=","`, a line would like like:

```csv
word,translation,"inflection1,inflection2,inflection3"
word,translation,"term\,with\,commas,normal"
```

Here is a simple script that creates such CSV file (without pyglossary library):
[doc/format-desc/csv-create.py](../format-desc/csv-create.py)

### Dictionary Applications/Tools

| Name & Website | Source code | License | Platforms | Language |
| -------------- | ----------- | ------- | --------- | -------- |
| [LibreOffice Calc](https://www.libreoffice.org/discover/calc/) | [git.libreoffice.org/core](https://git.libreoffice.org/core) | MPL/GPL | Linux, Windows, Mac | C++ |
| [Microsoft Excel](https://www.microsoft.com/en-us/microsoft-365/excel) | ― | Proprietary | Windows |  |

### Related Formats

- [Tabfile (.txt, .dic)](./tabfile.md)
