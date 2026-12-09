"""
Experimental AyanDict SQLite reader and writer.

SQLite databases used by the AyanDict dictionary app. Provides ``Reader``
and ``Writer`` for bilingual tables stored in ``.db`` files.

To use this plugin, create a symbolic link from this directory to user plugins
directory, which is ~/.config/pyglossary/plugins/ on Linux or *BSD
See User Plugins section of README.md or
https://github.com/ilius/pyglossary#user-plugins
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pyglossary.option import BoolOption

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
lname = "ayandict_sqlite"
name = "AyanDictSQLite"
description = "AyanDict SQLite"
extensions = ()
extensionCreate = ".db"
singleFile = True
kind = "binary"
wiki = ""
website = (
	"https://github.com/ilius/ayandict",
	"ilius/ayandict",
)
optionsProp: dict[str, Option] = {
	"fuzzy": BoolOption(
		comment="Create fuzzy search data",
	),
}
