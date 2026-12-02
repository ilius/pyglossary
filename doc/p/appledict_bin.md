## AppleDict Binary

<!--
This document is generated from source code. Do NOT edit.
To update, modify plugins/appledict_bin/__init__.py file, then run ./scripts/gen
-->

### General Information

| Attribute | Value |
| --------- | ----- |
| Name | AppleDictBin |
| snake_case_name | appledict_bin |
| Description | AppleDict Binary |
| Extensions | `.dictionary`, `.data` |
| Read support | Yes |
| Write support | Yes |
| Single-file | No |
| Kind | 🔢 binary |
| Sort-on-write | No (by default) |
| Sort key | (`headword_lower`) |
| Wiki | ― |
| Website | [Dictionary User Guide for Mac](https://support.apple.com/en-gu/guide/dictionary/welcome/mac) |

### Read options

| Name | Default | Type | Comment |
| ---- | ------- | ---- | ------- |
| html | `True` | bool | Entries are HTML |
| html_full | `True` | bool | Turn every entry's definition into an HTML document |

### Write options

| Name | Default | Type | Comment |
| ---- | ------- | ---- | ------- |
| clean_html | `True` | bool | use BeautifulSoup parser |
| css |  | str | custom .css file path |
| indexes |  | str | Additional indexes to dictionary entries |

### Dependencies for reading

PyPI Links: [lxml](https://pypi.org/project/lxml), [biplist](https://pypi.org/project/biplist)

To install, run:

```sh
pip3 install lxml biplist
```

### Dependencies for writing

PyPI Links: [lxml](https://pypi.org/project/lxml), [beautifulsoup4](https://pypi.org/project/beautifulsoup4), [html5lib](https://pypi.org/project/html5lib), [colorize-pinyin](https://pypi.org/project/colorize-pinyin), [pymorphy3](https://pypi.org/project/pymorphy3)

To install, run

```sh
pip3 install lxml beautifulsoup4 html5lib colorize-pinyin pymorphy3
```

### Dictionary Applications/Tools

| Name & Website | Source code | License | Platforms | Language |
| -------------- | ----------- | ------- | --------- | -------- |
| [Apple Dictionary](https://support.apple.com/en-gu/guide/dictionary/welcome/mac) | ― | Proprietary | Mac |  |

### Related Formats

- [AppleDict Source](./appledict.md)
