## FreeDict (.tei)

<!--
This document is generated from source code. Do NOT edit.
To update, modify plugins/freedict/__init__.py file, then run ./scripts/gen
-->

### General Information

| Attribute | Value |
| --------- | ----- |
| Name | FreeDict |
| snake_case_name | freedict |
| Description | FreeDict (.tei) |
| Extensions | `.tei` |
| Read support | Yes |
| Write support | No |
| Single-file | Yes |
| Kind | 📝 text |
| Wiki | [@freedict/fd-dictionaries/wiki](https://github.com/freedict/fd-dictionaries/wiki) |
| Website | [FreeDict.org](https://freedict.org/) |

### Read options

| Name | Default | Type | Comment |
| ---- | ------- | ---- | ------- |
| defi_format | `h` | str | Definition format: h (HTML), m (Markdown) or x (XDXF) |
| auto_rtl | `True` | bool | Auto-detect and mark Right-to-Left text |
| auto_comma | `True` | bool | Auto-detect comma sign based on text |
| comma | `, ` | str | Comma sign (following space) to use as separator |
| term_title | `False` | bool | Add headwords title to beginning of definition |
| pron_color | `gray` | str | Pronunciation color |
| gram_color | `green` | str | Grammar color |
| usage_color | `green` | str | Usage label color |
| label_color | `darkblue` | str | Label color |
| example_padding | `10` | int | Padding for examples (in px) |
| tag_brackets | `True` | bool | Show brackets around usage/label tags (HTML and XDXF only) |

### Dependencies for reading

PyPI Links: [lxml](https://pypi.org/project/lxml)

To install, run:

```sh
pip3 install lxml
```

### Supported TEI structure and rendering

See [doc/freedict/tei-support.md](../freedict/tei-support.md) for the TEI elements the
reader understands and how they are rendered as HTML, Markdown or XDXF.
