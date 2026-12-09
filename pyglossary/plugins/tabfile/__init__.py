"""
PyGlossary Tabfile format plugin.

Tab-separated and related plain-text glossaries with one term per line.
Registers both ``Reader`` and ``Writer`` for ``.txt``, ``.tab``, and ``.tsv``
files, with options for encoding, resources, and optional file splitting.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pyglossary.option import (
	BoolOption,
	EncodingOption,
	FileSizeOption,
)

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
lname = "tabfile"
name = "Tabfile"
description = "Tabfile (.txt, .dic)"
extensions = (".txt", ".tab", ".tsv")
extensionCreate = ".txt"
singleFile = True
kind = "text"
wiki = "https://en.wikipedia.org/wiki/Tab-separated_values"
website = None
relatedFormats: list[str] = ["Csv"]

optionsProp: dict[str, Option] = {
	"encoding": EncodingOption(),
	"enable_info": BoolOption(
		comment="Enable glossary info / metedata",
	),
	"resources": BoolOption(
		comment="Enable resources / data files",
	),
	"file_size_approx": FileSizeOption(
		comment="Split up by given approximate file size\nexamples: 100m, 1g",
	),
	"term_title": BoolOption(
		comment="Add headwords title to beginning of definition",
	),
}

docTail = """### Encoding

The file is decoded with the `encoding` read/write option (default `utf-8`).
A byte order mark (BOM) at the beginning of the file is ignored.

### File format specification

See [doc/tabfile-spec.md](./doc/tabfile-spec.md)."""
