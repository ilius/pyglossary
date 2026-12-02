"""
PyGlossary AppleDict binary format plugin.

macOS/iOS ``.dictionary`` and ``.data`` binary packages. Reads keys, HTML
definitions, plist metadata, and keyed index streams from installed Apple
Dictionary bundles, and writes binary bundles readable by this plugin.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pyglossary.option import BoolOption, StrOption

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
lname = "appledict_bin"
name = "AppleDictBin"
description = "AppleDict Binary"
extensions = (".dictionary", ".data")
extensionCreate = ".dictionary/"
singleFile = False
kind = "binary"
wiki = ""
website = (
	"https://support.apple.com/en-gu/guide/dictionary/welcome/mac",
	"Dictionary User Guide for Mac",
)
relatedFormats: list[str] = ["AppleDict"]
optionsProp: dict[str, Option] = {
	"html": BoolOption(comment="Entries are HTML"),
	"html_full": BoolOption(
		comment="Turn every entry's definition into an HTML document",
	),
	"clean_html": BoolOption(comment="use BeautifulSoup parser"),
	"css": StrOption(comment="custom .css file path"),
	"indexes": StrOption(
		customValue=False,
		values=["", "ru", "zh"],
		comment="Additional indexes to dictionary entries",
	),
}
