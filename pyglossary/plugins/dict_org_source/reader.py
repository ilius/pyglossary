"""
Read DICT.org dictfmt ``.dtxt`` source files.

Parses colon-delimited source entries consumed by ``dictfmt``. Each entry begins
with a headword enclosed in colons and continues until the next headword line.
``:##key:value`` lines restore glossary metadata.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pyglossary.core import log
from pyglossary.text_reader import TextGlossaryReader

from ._common import splitHeadwords

if TYPE_CHECKING:
	import io

__all__ = ["Reader"]


class Reader(TextGlossaryReader):
	"""Read DICT.org dictfmt source files."""

	defiFormats = ["m", "h", "b"]

	_encoding: str = "utf-8"
	_term_sep: str = "|"

	@classmethod
	def isInfoWord(cls, word: str) -> bool:
		return word.startswith("##")

	@classmethod
	def fixInfoWord(cls, word: str) -> str:
		return word.lstrip("#")

	def _calcFilzeSize(self, cfile: io.TextIOBase, _filename: str) -> None:
		# The source file size is not part of the glossary metadata, so do not
		# store it as ``input_file_size`` like TextGlossaryReader normally does.
		if cfile.seekable():
			cfile.seek(0, 2)
			self._fileSize = cfile.tell()
			cfile.seek(0)
		else:
			log.warning("DictOrgSource Reader: file is not seekable")

	def setInfo(self, key: str, value: str) -> None:
		if key == "input_file_size":
			return
		self._glos.setInfo(key, value)

	def nextBlock(self) -> tuple[str | list[str], str, None] | None:
		line = self.readline()
		while line and not line.startswith(":"):
			# Text before the first headword belongs to the dictionary header.
			line = self.readline()
		if not line:
			raise StopIteration

		word, sep, defi = line.rstrip("\n\r")[1:].partition(":")
		if not sep:
			log.warning(f"ignoring malformed entry line: {line.rstrip()!r}")
			return None

		defiLines = [defi]
		while True:
			nextLine = self.readline()
			if not nextLine:
				break
			if nextLine.startswith(":"):
				self._bufferLine = nextLine
				break
			defiLines.append(nextLine.rstrip("\n\r"))

		return splitHeadwords(word, self._term_sep), "\n".join(defiLines), None
