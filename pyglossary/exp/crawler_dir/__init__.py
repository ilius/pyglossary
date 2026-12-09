# mypy: ignore-errors
"""
Experimental PyGlossary crawler directory format plugin.

Directory of crawled web pages indexed as glossary entries (``.crawler/``).
Registers ``Reader`` and ``Writer`` for offline mirrors with HTML definitions
and relative link rewriting.

To use this plugin, create a symbolic link from this directory to user plugins
directory, which is ~/.config/pyglossary/plugins/ on Linux or *BSD
See User Plugins section of README.md or
https://github.com/ilius/pyglossary#user-plugins
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pyglossary.option import StrOption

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
lname = "crawler_dir"
name = "CrawlerDir"
description = "Crawler Directory"
extensions = (".crawler",)
extensionCreate = ".crawler/"
singleFile = True
kind = "directory"
wiki = ""
website = None
optionsProp: dict[str, Option] = {
	"compression": StrOption(
		values=["", "gz", "bz2", "lzma"],
		comment="Compression Algorithm",
	),
}
