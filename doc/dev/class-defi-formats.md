# Definition format metadata (`defiFormats`)

Every plugin `Reader` and `Writer` class declares a `defiFormats` class
attribute. It documents how the plugin handles definition formats, using the
same one-letter codes as `Entry.defiFormat`:

| Code | Meaning |
| --- | --- |
| `m` | plain text |
| `h` | HTML |
| `x` | XDXF |
| `b` | binary / resource data entry |

## Readers: `defiFormats: list[str]`

A reader lists the definition formats it can produce. The list contains output
formats, not source formats. The first item is the default format: the one the
reader produces when the input does not specify a format or the relevant option
is left at its default.

```python
class Reader:
	defiFormats = ["h", "m", "b"]  # h is the default output format
```

A reader that produces no glossary entries, such as the info reader, uses an
empty list:

```python
class Reader:
	defiFormats = []
```

## Writers: `defiFormats: dict[str, str]`

A writer maps each input definition format to the format(s) it writes. The key
is the incoming `entry.defiFormat`; the value describes the output.

- An unchanged format maps to itself:

  ```python
  defiFormats = {
  	"m": "m",
  	"h": "h",
  	"x": "x",
  	"b": "b",
  }
  ```

- A converted format maps to the output format:

  ```python
  defiFormats = {
  	"m": "m",
  	"h": "h",
  	"x": "h",  # XDXF is converted to HTML
  	"b": "b",
  }
  ```

- An accepted format that is dropped maps to `""`:

  ```python
  defiFormats = {
  	"m": "",  # dropped
  	"h": "",  # dropped
  	"x": "x",  # only XDXF entries are written
  	"b": "",  # dropped
  }
  ```

- If the output depends on a writer option, list every possible output and put
  the default first. For example, if `word_title=False` writes plain text but
  `word_title=True` produces HTML:

  ```python
  defiFormats = {
  	"m": "mh",  # default m; h with word_title
  	"h": "h",
  	"x": "m",
  	"b": "b",
  }
  ```

Use all four keys (`"m"`, `"h"`, `"x"`, `"b"`) so that missing support is
explicit: a writer that cannot store resources uses `"b": ""`.

## Notes

- These attributes are currently metadata; nothing in the conversion pipeline
  reads them yet.
- `InfoWriter` also defines `defiFormats`, with every value `""` because it
  writes glossary metadata rather than definitions.
- Keep `"b"` only when the reader produces data entries or the writer stores
  them. Do not use `"b"` for ordinary text definitions.
