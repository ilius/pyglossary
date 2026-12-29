"""
Write glossary files in Tabfile format.

Emits one line per entry with a configurable delimiter between headword and
definition. Can append glossary info headers, embed resource references, and
split output when an approximate file size limit is set.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pyglossary.compress import stdCompressions

if TYPE_CHECKING:
	from collections.abc import Generator

	from pyglossary.stubs.glossary_types import EntryType, WriterGlossaryType

__all__ = ["Writer"]


class Writer:
	"""Write glossary files in Tabfile format."""

	defiFormats = {
		"m": "m",
		"h": "h",
		"x": "x",
		"b": "b",
	}

	_encoding: str = "utf-8"
	_enable_info: bool = True
	_resources: bool = True
	_file_size_approx: int = 0
	_term_title: bool = False

	compressions = stdCompressions

	def __init__(self, glos: WriterGlossaryType) -> None:
		self._glos = glos
		self._filename = ""

	def open(
		self,
		filename: str,
	) -> None:
		self._filename = filename

	def finish(self) -> None:
		pass

	def write(self) -> Generator[None, EntryType, None]:
		from pyglossary.text_writer import TextGlossaryWriter
		from pyglossary.utils.text_utils import escapeNTB

		writer = TextGlossaryWriter(
			self._glos,
			entryFmt="{word}\t{defi}\n",
			writeInfo=self._enable_info,
			outInfoKeysAliasDict=None,
		)
		writer.encoding = self._encoding
		writer.termListEncodeFunc = lambda parts: "|".join(
			escapeNTB(part, bar=True) for part in parts
		)
		writer.termEscapeFunc = escapeNTB
		writer.defiEscapeFunc = escapeNTB
		writer.ext = ".txt"
		writer.resources = self._resources
		writer.termTitle = self._term_title
		writer.fileSizeApprox = self._file_size_approx
		writer.open(self._filename)
		yield from writer.write()
		writer.finish()
