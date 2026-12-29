"""
Write JSON ``.json`` glossary export files.

Serializes glossary entries to a JSON array or object structure with headwords,
definitions, and optional metadata fields. Intended for interchange with tools
that consume PyGlossary JSON dumps.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pyglossary.compress import (
	# compressionOpen,
	stdCompressions,
)

if TYPE_CHECKING:
	from collections.abc import Generator

	from pyglossary.stubs.glossary_types import (
		EntryType,
		WriterGlossaryType,
	)

__all__ = ["Writer"]


class Writer:
	"""Write glossary files in JSON format."""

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
		self._filename = ""
		glos.preventDuplicateWords()

	def open(self, filename: str) -> None:
		self._filename = filename

	def finish(self) -> None:
		self._filename = ""

	def write(self) -> Generator[None, EntryType, None]:
		from json import dumps

		from pyglossary.text_writer import TextGlossaryWriter
		from pyglossary.utils.text_utils import joinByBar

		glos = self._glos
		encoding = self._encoding
		enable_info = self._enable_info
		resources = self._resources

		ensure_ascii = encoding == "ascii"

		def escape(st: str) -> str:
			return dumps(st, ensure_ascii=ensure_ascii)

		def encodeTerms(terms: list[str]) -> str:
			return escape(joinByBar(terms))

		writer = TextGlossaryWriter(
			glos,
			entryFmt="\t{word}: {defi},\n",
			writeInfo=enable_info,
		)
		writer.encoding = encoding
		writer.termListEncodeFunc = encodeTerms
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
