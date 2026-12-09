"""
Experimental SQLite-backed glossary reader and writer.

This module is not currently used anywhere. It was an attempt to store glossary
entries in a SQLite database that can be converted to StarDict directly, letting
SQLite handle the sorting instead of loading all entries into RAM or writing a
separate temporary SQLite file for sorting.
"""

from __future__ import annotations

from os.path import isfile
from typing import TYPE_CHECKING

from pyglossary.core import log
from pyglossary.glossary_utils import Error
from pyglossary.utils.text_utils import (
	joinByBar,
	splitByBar,
)

if TYPE_CHECKING:
	import sqlite3
	from collections.abc import Generator, Iterator

	from pyglossary.stubs.glossary_types import (
		EntryType,
		ReaderGlossaryType,
		WriterGlossaryType,
	)


class Writer:
	"""Write StarDict glossary data to SQLite."""

	def __init__(self, glos: WriterGlossaryType) -> None:
		self._glos = glos
		self._clear()

	def _clear(self) -> None:
		self._filename = ""
		self._con: sqlite3.Connection | None
		self._cur: sqlite3.Cursor | None

	def open(self, filename: str) -> None:
		import sqlite3

		if isfile(filename):
			raise OSError(f"file {filename!r} already exists")
		self._filename = filename
		self._con = sqlite3.connect(filename)
		self._cur = self._con.cursor()
		self._con.execute(
			"CREATE TABLE dict ("
			"term TEXT,"
			"termlower TEXT,"
			"alts TEXT,"
			"defi TEXT,"
			"defiFormat CHAR(1),"
			"bindata BLOB)",
		)
		self._con.execute(
			"CREATE INDEX dict_sortkey ON dict(termlower, term);",
		)

	def write(self) -> Generator[None, EntryType, None]:
		con = self._con
		cur = self._cur
		if not (con and cur):
			log.error(f"write: {con=}, {cur=}")
			return
		count = 0
		while True:
			entry = yield
			if entry is None:
				break
			term = entry.l_term[0]
			alts = joinByBar(entry.l_term[1:])
			defi = entry.defi
			defiFormat = entry.defiFormat
			bindata = None
			if entry.isData():
				bindata = entry.data
			cur.execute(
				"insert into dict("
				"term, termlower, alts, "
				"defi, defiFormat, bindata)"
				" values (?, ?, ?, ?, ?, ?)",
				(
					term,
					term.lower(),
					alts,
					defi,
					defiFormat,
					bindata,
				),
			)
			count += 1
			if count % 1000 == 0:
				con.commit()

		con.commit()

	def finish(self) -> None:
		if self._cur:
			self._cur.close()
		if self._con:
			self._con.close()
		self._clear()


class Reader:
	"""Read StarDict glossary data from SQLite."""

	def __init__(self, glos: ReaderGlossaryType) -> None:
		self._glos = glos
		self._clear()

	def _clear(self) -> None:
		self._filename = ""
		self._con: sqlite3.Connection | None
		self._cur: sqlite3.Cursor | None

	def open(self, filename: str) -> None:
		from sqlite3 import connect

		self._filename = filename
		self._con = connect(filename)
		self._cur = self._con.cursor()
		# self._glos.setDefaultDefiFormat("m")

	def __len__(self) -> int:
		if self._cur is None:
			return 0
		self._cur.execute("select count(*) from dict")
		row = self._cur.fetchone()
		assert row is not None
		value: int = row[0]
		return value

	def __iter__(self) -> Iterator[EntryType]:
		if self._cur is None:
			raise Error("SQLite cursor is closed")
		self._cur.execute(
			"select term, alts, defi, defiFormat from dict order by termlower, term",
		)
		for row in self._cur:
			terms = [row[0]] + splitByBar(row[1])
			defi = row[2]
			defiFormat = row[3]
			yield self._glos.newEntry(terms, defi, defiFormat=defiFormat)

	def close(self) -> None:
		if self._cur:
			self._cur.close()
		if self._con:
			self._con.close()
		self._clear()
