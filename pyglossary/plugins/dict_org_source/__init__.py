"""
PyGlossary DICT.org source format plugin.

Plain-text source consumed by ``dictfmt`` to build DICT.org databases.
``Reader`` parses ``.dtxt`` source entries, and ``Writer`` emits files suitable
for the dictfmt toolchain.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pyglossary.option import BoolOption, EncodingOption, StrOption

from .reader import Reader
from .writer import Writer

if TYPE_CHECKING:
	from pyglossary.option import Option

__all__ = [
	"Reader",
	"Writer",
	"description",
	"enable",
	"extensionCreate",
	"extensions",
	"kind",
	"lname",
	"name",
	"optionsProp",
	"singleFile",
	"website",
	"wiki",
]

enable = True
lname = "dict_org_source"
name = "DictOrgSource"
description = "DICT.org dictfmt source file"
extensions = (".dtxt",)
extensionCreate = ".dtxt"
singleFile = True
kind = "text"
wiki = "https://en.wikipedia.org/wiki/DICT"
website = (
	"https://github.com/cheusov/dictd",
	"@cheusov/dictd",
)
relatedFormats: list[str] = ["DictOrg", "Dictunformat"]
optionsProp: dict[str, Option] = {
	"encoding": EncodingOption(),
	"term_sep": StrOption(
		comment="separator for headword and alternates",
	),
	"remove_html_all": BoolOption(comment="Remove all HTML tags"),
}

docTail = """### Encoding

The file is decoded with the `encoding` read option (default `utf-8`).
A byte order mark (BOM) at the beginning of the file is ignored.

### Commands

Pass the same separator to PyGlossary (`term_sep`) and `dictfmt`
(`--headword-separator`). `--break-headwords` is optional and writes alternate
headwords on separate lines in the `.dict` file.

`dictfmt -j` reads colon-delimited `.dtxt` source files. `dictfmt -t` is for
[dictunformat output](./doc/p/dictunformat.md); see that format's documentation.

#### Separator `|` (default)

Build a DICT.org database from a `.dtxt` source file with the official
`dictfmt` command:

```sh
dictfmt -j --utf8 --headword-separator '|' --break-headwords \\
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
dictfmt -j --utf8 --headword-separator ';   ' --break-headwords \\
  -s "My Dictionary" mydict < mydict.dtxt
```

Read a `.dtxt` file with PyGlossary:

```sh
pyglossary mydict.dtxt mydict.txt --json-read-options='{"term_sep": ";   "}'
```

Write a `.dtxt` file with PyGlossary:

```sh
pyglossary mydict.txt mydict.dtxt --json-write-options='{"term_sep": ";   "}'
```"""
