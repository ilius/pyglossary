"""
Read dict.cc split SQLite3 dictionary shards.

Opens multiple dict.cc ``.db`` shard files from a split export and merges term
queries across databases. Produces unified glossary entries with the same schema
as the monolithic dict.cc reader.
"""

from __future__ import annotations

import html
from typing import TYPE_CHECKING

from pyglossary.core import log

if TYPE_CHECKING:
	import sqlite3
	from collections.abc import Iterator

	from pyglossary.stubs.glossary_types import EntryType, ReaderGlossaryType


__all__ = ["Reader"]


class Reader:
	"""Read dict.cc split glossary files."""

	defiFormats = ["m"]

	useByteProgress = False

	def __init__(self, glos: ReaderGlossaryType) -> None:
		self._glos = glos
		self._clear()

	def _clear(self) -> None:
		self._filename = ""
		self._con: sqlite3.Connection | None = None
		self._cur: sqlite3.Cursor | None = None

	def open(self, filename: str) -> None:
		from sqlite3 import connect

		self._filename = filename
		self._con = connect(filename)
		self._cur = self._con.cursor()
		self._glos.setDefaultDefiFormat("m")

	def countResourceFiles(self) -> int:
		return 0

	def __len__(self) -> int:
		if self._cur is None:
			raise ValueError("cur is None")
		self._cur.execute("select count(*) * 2 from main_ft")
		row = self._cur.fetchone()
		assert row is not None
		value: int = row[0]
		return value

	def iterRows(
		self,
		column1: str,
		column2: str,
	) -> Iterator[tuple[str, str, str]]:
		if self._cur is None:
			raise ValueError("cur is None")
		self._cur.execute(
			f"select {column1}, {column2}, entry_type from main_ft order by {column1}",
		)
		for row in self._cur.fetchall():
			term1 = row[0]
			term2 = row[1]
			try:
				term1 = html.unescape(term1)
			except Exception as e:
				log.error(f"html.unescape({term1!r}) -> {e}")
			try:
				term2 = html.unescape(term2)
			except Exception as e:
				log.error(f"html.unescape({term2!r}) -> {e}")
			yield term1, term2, row[2]

	def _iterOneDirection(
		self,
		column1: str,
		column2: str,
	) -> Iterator[EntryType]:
		for term, defi, entry_type in self.iterRows(column1, column2):
			if entry_type:
				term = f"{term} {{{entry_type}}}"  # noqa: PLW2901
			yield self._glos.newEntry(term, defi, defiFormat="m")

	def __iter__(self) -> Iterator[EntryType]:
		yield from self._iterOneDirection("term1", "term2")
		yield from self._iterOneDirection("term2", "term1")

	def close(self) -> None:
		if self._cur:
			self._cur.close()
		if self._con:
			self._con.close()
		self._clear()
