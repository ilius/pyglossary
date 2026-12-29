"""
PyGlossary FreeDict format plugin.

TEI XML dictionaries from the FreeDict project (``.tei``). Read-only
``Reader`` parses TEI entries, resolves XIncludes, and builds definitions with
detected source/target languages. The ``defi_format`` read option selects HTML
(default), Markdown or XDXF definitions.
"""

from .options import optionsProp
from .reader import Reader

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
lname = "freedict"
name = "FreeDict"
description = "FreeDict (.tei)"
extensions = (".tei",)
extensionCreate = ".tei"
singleFile = True
kind = "text"
wiki = "https://github.com/freedict/fd-dictionaries/wiki"
website = (
	"https://freedict.org/",
	"FreeDict.org",
)

docTail = """### Supported TEI structure and rendering

See [doc/freedict/tei-support.md](./doc/freedict/tei-support.md) for the TEI elements the
reader understands and how they are rendered as HTML, Markdown or XDXF."""
