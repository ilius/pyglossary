"""
PyGlossary WordNet format plugin.

Princeton WordNet lexical database files. Read-only ``Reader`` maps synsets,
lemmas, and gloss text into glossary entries for English WordNet distributions.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pyglossary.option import BoolOption, StrOption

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
lname = "wordnet"
name = "Wordnet"
description = "WordNet (Princeton)"
extensions = ()
extensionCreate = ""
singleFile = False
kind = "directory"
wiki = "https://en.wikipedia.org/wiki/WordNet"
website = (
	"https://wordnet.princeton.edu/",
	"WordNet - A Lexical Database for English",
)

# key is option/argument name, value is instance of Option
optionsProp: dict[str, Option] = {
	"term_title": BoolOption(
		comment="Add headwords title to beginning of definition",
	),
	"gram_color": StrOption(
		comment="Grammar color",
	),
}
