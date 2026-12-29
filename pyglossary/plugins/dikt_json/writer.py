# mypy: ignore-errors
# from https://github.com/maxim-saplin/pyglossary

"""
Write DIKT JSON dictionary export files.

Emits glossary entries in the DIKT JSON schema used by DIKT mobile dictionary
apps. Serializes headwords, definitions, and optional fields to a compressed
``.json`` output.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from pyglossary.compress import stdCompressions

if TYPE_CHECKING:
	from collections.abc import Generator

	from pyglossary.stubs.glossary_types import EntryType, WriterGlossaryType

__all__ = ["Writer"]


class Writer:
	"""Write glossary files in DIKT JSON format."""

	defiFormats = {
		"m": "m",
		"h": "h",
		"x": "x",
		"b": "b",
	}

	_encoding: str = "utf-8"
	_enable_info: bool = True
	_resources: bool = True
	_term_title: bool = False

	compressions = stdCompressions

	def __init__(self, glos: WriterGlossaryType) -> None:
		self._glos = glos
		self._filename = None
		glos.preventDuplicateWords()

	def open(self, filename: str) -> None:
		self._filename = filename

	def finish(self) -> None:
		self._filename = None

	def write(self) -> Generator[None, EntryType, None]:
		from json import dumps

		from pyglossary.text_writer import TextGlossaryWriter

		glos = self._glos
		encoding = self._encoding
		enable_info = self._enable_info
		resources = self._resources

		ensure_ascii = encoding == "ascii"

		def escape(st: str) -> str:
			# remove styling from HTML tags
			st2 = re.sub(r' style="[^"]*"', "", st)
			st2 = re.sub(r' class="[^"]*"', "", st2)
			st2 = re.sub(r"<font [^>]*>", "", st2)
			st2 = st2.replace("</font>", "")
			st2 = re.sub(r"\n", "", st2)
			st2 = st2.replace("<div></div>", "")
			st2 = st2.replace("<span></span>", "")
			# fix russian dictionary issues,
			# such as hyphenation in word (e.g. абб{[']}а{[/']}т)
			st2 = re.sub(r"\{\['\]\}", "", st2)
			st2 = re.sub(r"\{\[/'\]\}", "", st2)
			return dumps(st2, ensure_ascii=ensure_ascii)

		writer = TextGlossaryWriter(
			glos,
			entryFmt="\t{word}: {defi},\n",
			writeInfo=enable_info,
		)
		writer.encoding = encoding
		writer.termEscapeFunc = escape
		writer.defiEscapeFunc = escape
		writer.ext = ".json"
		writer.head = "{\n"
		writer.tail = '\t"": ""\n}'
		writer.resources = resources
		writer.termTitle = self._term_title
		writer.open(self._filename)
		yield from writer.write()
		writer.finish()
