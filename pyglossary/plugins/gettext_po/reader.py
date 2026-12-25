"""
Read Gettext ``.po`` translation catalog files.

Parses GNU gettext PO message catalogs into glossary entries keyed by ``msgid``.
Uses ``msgstr`` text as definitions. The plural ``msgid_plural`` is read as an
alternate term. Comments are skipped, and a non-empty ``msgctxt`` is appended to
the term as ``term (context)`` to disambiguate repeated ``msgid`` values.
"""

from __future__ import annotations

import re
from os.path import isdir, join
from typing import TYPE_CHECKING

from pyglossary.core import exc_note, log, pip
from pyglossary.utils.io_utils import nullTextIO
from pyglossary.utils.os_utils import countFilesRecursive, listFilesRecursiveRelPath
from pyglossary.utils.text_utils import splitByBar

if TYPE_CHECKING:
	import io
	from collections.abc import Iterator

	from pyglossary.stubs.glossary_types import EntryType, ReaderGlossaryType

__all__ = ["Reader"]

_keywordRE = re.compile(
	r'(msgctxt|msgid|msgid_plural|msgstr)(\[\d+\])?(?:[ \t]+|(?=")|$)',
)


class Reader:
	"""Read Gettext Po glossary files."""

	defiFormats = ["m", "h", "b"]

	useByteProgress = False
	depends = {
		"polib": "polib",
	}

	def __init__(self, glos: ReaderGlossaryType) -> None:
		"""Initialize the reader for the given glossary."""
		self._glos = glos
		self._alts = glos.alts
		self.clear()

	def clear(self) -> None:
		"""Reset filename, file handle, and resource state."""
		self._filename = ""
		self._file: io.TextIOBase = nullTextIO
		self._entryCount: int | None = None
		self._resDir = ""
		self._resCount = 0

	def open(self, filename: str) -> None:
		"""Open a PO file and detect an optional resource directory."""
		self._filename = filename
		self._file = open(filename, encoding="utf-8")
		self._resDir = filename + "_res"
		resCount = 0
		if not isdir(self._resDir):
			self._resDir = ""
		elif self._glos.progressbar:
			log.info("Counting resource files...")
			resCount = countFilesRecursive(self._resDir)
			log.info(f"Found {resCount} resource files")
		self._resCount = resCount

	def close(self) -> None:
		"""Close the PO file and reset reader state."""
		self._file.close()
		self._file = nullTextIO
		self.clear()

	def __len__(self) -> int:
		"""Return the number of entries in the PO file."""
		from pyglossary.utils.file_utils import fileCountLines

		if self._entryCount is None:
			log.debug("Try not to use len(reader) as it takes extra time")
			self._entryCount = fileCountLines(
				self._filename,
				newline=b"\nmsgid",
			)
		return self._entryCount

	def countResourceFiles(self) -> int:
		"""Return the number of resource files found next to the PO file."""
		return self._resCount

	def makeEntry(
		self,
		word: str,
		plural: str,
		context: str,
		defis: list[str],
	) -> EntryType:
		"""Create a glossary entry from a parsed PO message."""
		defi = "\n".join(filter(None, defis))
		if self._alts:
			terms = splitByBar(word)
			if context:
				terms = [f"{term} ({context})" for term in terms]
			if plural:
				terms += splitByBar(plural)
			return self._glos.newEntry(terms, defi)
		if context:
			word = f"{word} ({context})"
		return self._glos.newEntry(word, defi)

	@staticmethod
	def _unquote(value: str) -> str:
		"""Strip surrounding double quotes from a PO string value."""
		if not value.startswith('"'):
			return value
		if len(value) < 2 or value[-1] != '"':
			raise ValueError("invalid po line: line")
		return value[1:-1]

	def _iterPoFields(self) -> Iterator[tuple[str, bool, str]]:
		"""Yield keyword, indexed flag, and unescaped value per PO field."""
		try:
			from polib import unescape as po_unescape
		except ModuleNotFoundError as e:
			exc_note(e, f"Run `{pip} install polib` to install")
			raise

		keyword = ""
		indexed = False
		value = ""
		hasValue = False
		for line_ in self._file:
			line = line_.strip()  # noqa: PLW2901
			if not line or line.startswith("#"):
				continue
			m = _keywordRE.match(line)
			if m:
				if hasValue:
					yield keyword, indexed, value
				keyword = m[1]
				indexed = bool(m[2])
				line = line[m.end() :]
				value = ""
				hasValue = True
			value += self._unquote(po_unescape(line))
		if hasValue:
			yield keyword, indexed, value

	def _iterPoEntries(self) -> Iterator[EntryType]:
		"""Yield glossary entries parsed from PO messages."""
		term = ""
		plural = ""
		context = ""
		defis: list[str] = []
		keyword = ""
		prevMsgstrIndexed = False
		for keyword_, indexed, value in self._iterPoFields():
			if keyword_ in {"msgctxt", "msgid"}:
				if not (keyword_ == "msgid" and keyword == "msgctxt"):
					if term:
						yield self.makeEntry(term, plural, context, defis)
					# TODO: parse defi and set glos info?
					# but this should be done in self.open
					term = ""
					plural = ""
					context = ""
					defis = []
				if keyword_ == "msgid":
					term += value
				else:
					context += value
			elif keyword_ == "msgid_plural":
				plural += value
			elif keyword_ == "msgstr":
				if keyword == "msgstr" and not (prevMsgstrIndexed and indexed):
					log.error("msgid omitted!")
					defis = []
				defis.append(value)
				prevMsgstrIndexed = indexed
			keyword = keyword_
		if term:
			yield self.makeEntry(term, plural, context, defis)

	def _iterResourceEntries(self) -> Iterator[EntryType]:
		"""Yield data entries for files in the resource directory."""
		resDir = self._resDir
		for fname in listFilesRecursiveRelPath(resDir):
			with open(join(resDir, fname), "rb") as file:
				yield self._glos.newDataEntry(fname, file.read())

	def __iter__(self) -> Iterator[EntryType]:
		"""Yield PO entries followed by resource entries."""
		entryCount = 0
		for entry in self._iterPoEntries():
			entryCount += 1
			yield entry
		for entry in self._iterResourceEntries():
			entryCount += 1
			yield entry
		self._entryCount = entryCount
