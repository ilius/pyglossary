"""
PyGlossary DICT.org source format plugin.

Plain-text source consumed by ``dictfmt`` to build DICT.org databases.
``Reader`` parses ``.dtxt`` source entries, and ``Writer`` emits files suitable
for the dictfmt toolchain.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pyglossary.option import BoolOption, EncodingOption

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
	"remove_html_all": BoolOption(comment="Remove all HTML tags"),
}

docTail = """### Encoding

The file is decoded with the `encoding` read option (default `utf-8`).
A byte order mark (BOM) at the beginning of the file is ignored."""
