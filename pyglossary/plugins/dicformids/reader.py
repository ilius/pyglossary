# mypy: ignore-errors
"""
Read DictionaryForMIDs ``.mids`` project directories.

Walks DictionaryForMIDs folder layouts and loads tab-separated vocabulary files
via the tabfile reader. Assembles numbered lesson files into a single glossary
stream.
"""

from __future__ import annotations

import operator
import os
import re
from os.path import join
from typing import TYPE_CHECKING

from pyglossary.plugins.tabfile import Reader as TabfileReader

if TYPE_CHECKING:
	from collections.abc import Iterator

	from pyglossary.stubs.glossary_types import EntryType, ReaderGlossaryType

__all__ = ["Reader"]


class Reader:
	"""Read Dicformids glossary files."""

	defiFormats = ["m", "h"]

	useByteProgress = False
	re_number = re.compile(r"\d+")

	def __init__(self, glos: ReaderGlossaryType) -> None:
		self._glos = glos
		self._tabFileNames: list[str] = []
		self._tabFileReader = None
		self._tabFileIter = None

	def open(self, dirname: str) -> None:
		self._dirname = dirname
		orderFileNames: list[tuple[int, str]] = []
		for fname in os.listdir(dirname):
			if not fname.startswith("directory"):
				continue
			try:
				num = int(self.re_number.findall(fname)[-1])
			except IndexError:
				pass
			else:
				orderFileNames.append((num, fname))
		orderFileNames.sort(
			key=operator.itemgetter(0),
			reverse=True,
		)
		self._tabFileNames = [x[1] for x in orderFileNames]
		self.nextTabFile()

	def countResourceFiles(self) -> int:
		return 0

	def __len__(self) -> int:
		return 0

	def __iter__(self) -> Iterator[EntryType]:
		return self

	def __next__(self) -> EntryType:
		while True:
			try:
				return next(self._tabFileIter)
			except StopIteration:
				self._tabFileReader.close()
				self.nextTabFile()

	def nextTabFile(self) -> None:
		try:
			tabFileName = self._tabFileNames.pop()
		except IndexError:
			raise StopIteration from None
		self._tabFileReader = TabfileReader(self._glos, hasInfo=False)
		self._tabFileReader.open(join(self._dirname, tabFileName))
		self._tabFileIter = iter(self._tabFileReader)

	def close(self) -> None:
		if self._tabFileReader:
			try:
				self._tabFileReader.close()
			except Exception:
				pass  # noqa: S110
		self._tabFileReader = None
		self._tabFileIter = None
		self._tabFileNames = []
