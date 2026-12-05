"""
PyGlossary XDXF lax format plugin.

Relaxed XDXF variant tolerant of imperfect or extension-heavy XML. Read-only
``Reader`` parses lax XDXF files and converts entries to glossary HTML with
fewer schema constraints than strict XDXF.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pyglossary.option import BoolOption, IntOption, StrOption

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
lname = "xdxf_lax"
name = "XdxfLax"
description = "XDXF Lax (.xdxf)"
extensions = ()
extensionCreate = ".xdxf"
singleFile = True
kind = "text"
wiki = "https://en.wikipedia.org/wiki/XDXF"
website = (
	"https://github.com/soshial/xdxf_makedict/tree/master/format_standard",
	"XDXF standard - @soshial/xdxf_makedict",
)
relatedFormats: list[str] = ["Xdxf", "XdxfCss"]
optionsProp: dict[str, Option] = {
	"html": BoolOption(comment="Entries are HTML"),
	"xsl": BoolOption(
		comment="Use XSL transformation",
	),
	"auto_rtl": BoolOption(
		comment="Auto-detect and mark Right-to-Left text",
	),
	"example_padding": IntOption(
		comment="Padding for examples (in px)",
		minim=0,
		maxim=10000,
		step=10,
	),
	"word_title": BoolOption(
		comment="Add headwords title to beginning of definition",
	),
	"pron_color": StrOption(
		comment="Pronunciation color",
	),
	"gram_color": StrOption(
		comment="Grammar color",
	),
}
