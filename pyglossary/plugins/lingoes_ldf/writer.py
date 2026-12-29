"""
Write Lingoes ``.ldf`` source dictionary files.

Serializes glossary entries to Lingoes LDF markup with headwords, translations,
and examples. Applies LDF escaping and optional compression for Lingoes import
tools.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pyglossary.compress import (
	# compressionOpen,
	stdCompressions,
)

if TYPE_CHECKING:
	from collections.abc import Generator

	from pyglossary.stubs.glossary_types import EntryType, WriterGlossaryType

__all__ = ["Writer"]


class Writer:
	"""Write glossary files in Lingoes LDF format."""

	defiFormats = {
		"m": "m",
		"h": "h",
		"x": "x",
		"b": "b",
	}

	compressions = stdCompressions

	_newline: str = "\n"
	_resources: bool = True

	def __init__(self, glos: WriterGlossaryType) -> None:
		self._glos = glos
		self._filename = ""

	def getInfo(self, key: str) -> str:
		return self._glos.getInfo(key).replace("\n", "<br>")

	def getAuthor(self) -> str:
		return self._glos.author.replace("\n", "<br>")

	def finish(self) -> None:
		self._filename = ""

	def open(self, filename: str) -> None:
		self._filename = filename

	@staticmethod
	def _defiEscapeFunc(defi: str) -> str:
		return defi.replace("\n", "<br/>")

	def write(self) -> Generator[None, EntryType, None]:
		from pyglossary.text_writer import TextGlossaryWriter

		newline = self._newline
		resources = self._resources
		head = (
			f"###Title: {self.getInfo('title')}\n"
			f"###Description: {self.getInfo('description')}\n"
			f"###Author: {self.getAuthor()}\n"
			f"###Email: {self.getInfo('email')}\n"
			f"###Website: {self.getInfo('website')}\n"
			f"###Copyright: {self.getInfo('copyright')}\n"
		)
		writer = TextGlossaryWriter(
			self._glos,
			entryFmt="{word}\n{defi}\n\n",
			writeInfo=False,
		)
		writer.defiEscapeFunc = self._defiEscapeFunc
		writer.ext = ".ldf"
		writer.head = head
		writer.newline = newline
		writer.resources = resources
		writer.open(self._filename)
		yield from writer.write()
		writer.finish()
