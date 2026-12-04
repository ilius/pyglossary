"""
Read JSON ``.json`` glossary export files.

Parses the flat JSON object produced by the ``Json`` writer, where each key is a
headword and its value is the definition. Keys starting with ``##`` restore
glossary metadata, and an empty key is ignored as an end-of-file marker.

Duplicate headwords are written by the ``Json`` writer with a ``" (N)"`` suffix
to keep object keys unique. The reader removes that suffix when the base key has
already been seen, restoring the original headword on round-trip.

The file is parsed incrementally with ``json.JSONDecoder.raw_decode`` so that
large dictionaries are not loaded into memory at once.
"""

from __future__ import annotations

import re
from json import JSONDecodeError, JSONDecoder
from os.path import isdir, join, splitext
from typing import TYPE_CHECKING, Any, cast

from pyglossary.compress import (
	compressionOpen,
	stdCompressions,
)
from pyglossary.core import log
from pyglossary.utils.io_utils import nullTextIO
from pyglossary.utils.os_utils import countFilesRecursive, listFilesRecursiveRelPath
from pyglossary.utils.text_utils import splitByBar, unescapeBar

if TYPE_CHECKING:
	import io
	from collections.abc import Iterator

	from pyglossary.stubs.glossary_types import EntryType, ReaderGlossaryType

__all__ = ["Reader"]

_READ_SIZE = 1 << 16
_WHITESPACE = " \t\r\n"
_DUPLICATE_SUFFIX = re.compile(r"^(.*) \((\d+)\)$")


class Reader:
	"""Read JSON glossary files."""

	defiFormats = ["m", "h", "b"]

	useByteProgress = True
	compressions = stdCompressions

	_encoding: str = "utf-8"
	_resources: bool = True

	def __init__(self, glos: ReaderGlossaryType) -> None:
		self._glos = glos
		self._decoder = JSONDecoder()
		self.clear()

	def clear(self) -> None:
		self._filename = ""
		self._file: io.TextIOBase = nullTextIO
		self._fileSize = 0
		self._entries: Iterator[tuple[str, Any]] = iter(())
		self._pending: tuple[str, Any] | None = None
		self._buffer = ""
		self._bytesConsumed = 0
		self._eof = False
		self._entryCount = 0
		self._resDir = ""
		self._resCount = 0

	def open(self, filename: str) -> None:
		self._filename = filename
		cfile = compressionOpen(
			filename,
			mode="rt",
			encoding=self._encoding,
			newline="",
		)
		self._file = cast("io.TextIOBase", cfile)

		if cfile.seekable():
			cfile.seek(0, 2)
			self._fileSize = cfile.tell()
			cfile.seek(0)

		self._entries = self._iterItems()
		item = self._nextItem()
		while item is not None and item[0].startswith("##"):
			key = item[0].lstrip("#")
			value = item[1]
			if key and isinstance(value, str) and value:
				self._glos.setInfo(key, value)
			item = self._nextItem()
		self._pending = item

		self._resDir = ""
		self._resCount = 0
		if self._resources:
			self._setResDir(f"{filename}_res")
			if not self._resDir:
				filenameNoExt, ext = splitext(filename)
				if ext.lstrip(".") in self.compressions:
					self._setResDir(f"{filenameNoExt}_res")

	def _setResDir(self, resDir: str) -> None:
		if not isdir(resDir):
			return
		if self._glos.progressbar:
			log.info("Counting resource files...")
			self._resCount = countFilesRecursive(resDir)
			log.info(f"Found {self._resCount} resource files")
		self._resDir = resDir

	def close(self) -> None:
		try:
			self._file.close()
		except Exception:
			log.exception(f"error while closing file {self._filename!r}")
		self.clear()

	def countResourceFiles(self) -> int:
		return self._resCount

	def __len__(self) -> int:
		return self._entryCount

	def _readMore(self) -> bool:
		if self._eof:
			return False
		chunk = self._file.read(_READ_SIZE)
		if not chunk:
			self._eof = True
			return False
		self._buffer += chunk
		return True

	def _drop(self, count: int) -> None:
		self._bytesConsumed += len(self._buffer[:count].encode(self._encoding))
		self._buffer = self._buffer[count:]

	def _skipWhitespace(self) -> None:
		while True:
			index = 0
			while index < len(self._buffer) and self._buffer[index] in _WHITESPACE:
				index += 1
			if index:
				self._drop(index)
			if self._buffer or not self._readMore():
				return

	def _expect(self, char: str) -> None:
		self._skipWhitespace()
		while not self._buffer and self._readMore():
			self._skipWhitespace()
		if not self._buffer:
			raise ValueError(f"Json Reader: expected {char!r}, got end of file")
		if self._buffer[0] != char:
			raise ValueError(
				f"Json Reader: expected {char!r}, got {self._buffer[0]!r}",
			)
		self._drop(1)

	def _decode(self) -> Any:
		self._skipWhitespace()
		while True:
			try:
				value, end = self._decoder.raw_decode(self._buffer)
			except JSONDecodeError:
				if self._readMore():
					continue
				raise
			self._drop(end)
			return value

	def _peek(self) -> str:
		self._skipWhitespace()
		while not self._buffer and self._readMore():
			self._skipWhitespace()
		return self._buffer[:1]

	def _iterItems(self) -> Iterator[tuple[str, Any]]:
		self._expect("{")
		if self._peek() == "}":
			self._drop(1)
			return

		while True:
			key = self._decode()
			if not isinstance(key, str):
				raise TypeError(
					f"Json Reader: expected string key, got {type(key).__name__}",
				)
			self._expect(":")
			value = self._decode()
			yield key, value

			self._skipWhitespace()
			char = self._peek()
			if char == ",":
				self._drop(1)
				continue
			if char == "}":
				self._drop(1)
				break
			raise ValueError(f"Json Reader: expected ',' or '}}', got {char!r}")

		self._skipWhitespace()
		if self._buffer.strip():
			raise ValueError("Json Reader: unexpected data after the JSON object")

	def _nextItem(self) -> tuple[str, Any] | None:
		try:
			return next(self._entries)
		except StopIteration:
			return None

	@staticmethod
	def _restoreTerm(term: str, seenTerms: set[str]) -> str:
		match = _DUPLICATE_SUFFIX.fullmatch(term)
		if match and int(match.group(2)) >= 2 and match.group(1) in seenTerms:
			return match.group(1)
		return term

	def _makeEntry(self, term: str, defi: str) -> EntryType:
		byteProgress = (self._bytesConsumed, self._fileSize) if self._fileSize else None
		word: str | list[str] = splitByBar(term) if self._glos.alts else unescapeBar(term)
		return self._glos.newEntry(word, defi, byteProgress=byteProgress)

	def __iter__(self) -> Iterator[EntryType]:
		entryCount = 0
		seenTerms: set[str] = set()
		item = self._pending
		self._pending = None
		while item is not None:
			term, defi = item
			if not term or term.startswith("##"):
				item = self._nextItem()
				continue
			term = self._restoreTerm(term, seenTerms)
			seenTerms.add(term)
			if not isinstance(defi, str):
				log.warning(f"Json Reader: skipping non-string definition for {term!r}")
				item = self._nextItem()
				continue
			entryCount += 1
			yield self._makeEntry(term, defi)
			item = self._nextItem()

		for fname in listFilesRecursiveRelPath(self._resDir):
			entryCount += 1
			with open(join(self._resDir, fname), "rb") as file:
				yield self._glos.newDataEntry(fname, file.read())

		self._entryCount = entryCount
