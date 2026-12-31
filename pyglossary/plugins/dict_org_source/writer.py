"""
Write DICT.org dictfmt ``.dtxt`` source files.

Exports glossary entries as plain-text source suitable for ``dictfmt`` indexing.
Writes headword and definition blocks that DICT.org tooling converts to
``.index`` dictionary bundles.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ._common import joinHeadwords

if TYPE_CHECKING:
	from collections.abc import Generator

	from pyglossary.stubs.glossary_types import EntryType, WriterGlossaryType

__all__ = ["Writer"]


class Writer:
	"""Write glossary files in DICT.org source format."""

	defiFormats = {
		"m": "m",
		"h": "mh",
		"x": "mx",
		"b": "",  # dropped
	}

	_encoding: str = "utf-8"
	_term_sep: str = "|"
	_remove_html_all: bool = True

	def __init__(self, glos: WriterGlossaryType) -> None:
		self._glos = glos
		self._filename = ""

	def finish(self) -> None:
		self._filename = ""

	def open(self, filename: str) -> None:
		self._filename = filename
		if self._remove_html_all:
			self._glos.removeHtmlTagsAll()
		# TODO: add another bool flag to only remove html tags that are not
		# supported by GtkTextView

	@staticmethod
	def _defiEscapeFunc(defi: str) -> str:
		return defi.replace("\r", "")

	def _encodeTerms(self, terms: list[str]) -> str:
		return joinHeadwords(terms, self._term_sep)

	def write(self) -> Generator[None, EntryType, None]:
		from pyglossary.text_writer import TextGlossaryWriter

		writer = TextGlossaryWriter(
			self._glos,
			entryFmt=":{word}:{defi}\n",
		)
		writer.defiEscapeFunc = self._defiEscapeFunc
		writer.termListEncodeFunc = self._encodeTerms
		writer.ext = ".dtxt"
		writer.encoding = self._encoding
		writer.open(self._filename)
		yield from writer.write()
		writer.finish()
