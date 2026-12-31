"""
PyGlossary dictunformat format plugin.

Output from the GNU ``dictunformat`` utility (``.dictunformat``). Read-only
``Reader`` parses the line-oriented dump back into glossary entries.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pyglossary.option import EncodingOption, StrOption

from .reader import Reader

if TYPE_CHECKING:
	from pyglossary.option import Option

__all__ = [
	"Reader",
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
lname = "dictunformat"
name = "Dictunformat"
description = "dictunformat output file"
extensions = (".dictunformat",)
extensionCreate = ".dictunformat"
singleFile = True
kind = "text"
wiki = "https://directory.fsf.org/wiki/Dictd"
website = (
	"https://github.com/cheusov/dictd/blob/master/dictunformat.1.in",
	"dictd/dictunformat.1.in - @cheusov/dictd",
)
relatedFormats: list[str] = ["DictOrg", "DictOrgSource"]
optionsProp: dict[str, Option] = {
	"encoding": EncodingOption(),
	"headword_separator": StrOption(
		comment="separator for headword and alternates",
	),
}

docTail = """### Encoding

The file is decoded with the `encoding` read option (default `utf-8`).
A byte order mark (BOM) at the beginning of the file is ignored.

### Commands

The official `dictunformat` command writes a `.dictunformat` file from an
`.index` file and its dictionary database on stdin:

```sh
dictunformat --headword-separator ';   ' mydict.index \\
  < mydict.dict > mydict.dictunformat
```

The official `dictfmt -t` command reads that file and creates a DICT.org
database. Pass matching `--headword-separator` for alternate headwords:

```sh
dictfmt -t --utf8 --headword-separator ';   ' \\
  -s "My Dictionary" mydict < mydict.dictunformat
```

Read a `.dictunformat` file with PyGlossary, matching the separator with the
`headword_separator` option (default `;   `):

```sh
pyglossary mydict.dictunformat mydict.txt \\
  --json-read-options='{"headword_separator": ";   "}'
```"""
