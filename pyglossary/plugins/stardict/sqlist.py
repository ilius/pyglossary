"""
StarDict SQLite synonym list buffering.

Maintains an in-memory or SQLite-backed list of StarDict synonym records during
write. Used by the StarDict writer to batch and flush ``.syn`` companion files.
"""

from __future__ import annotations

from os.path import isfile
from typing import TYPE_CHECKING, Any
from uuid import uuid1

from pyglossary.core import log

if TYPE_CHECKING:
	import sqlite3
	from collections.abc import Iterator, Sequence

	from pyglossary.stubs.glossary_types import EntryType


__all__ = [
	"IdxSqList",
	"SynSqList",
]


class _BaseSqList:
	"""Internal base sq list."""

	def __init__(
		self,
		database: str,
	) -> None:
		from sqlite3 import connect

		# the previous part's database may still be open, and Windows
		# can not rename an open file or rename onto an existing one
		if isfile(database):
			database = f"{database}.{uuid1().hex}"

		self._con: sqlite3.Connection | None = connect(database)
		self._cur: sqlite3.Cursor | None = self._con.cursor()

		if not database:
			raise ValueError(f"invalid {database=}")

		self._orderBy = "word_lower, word"
		self._sorted = False
		self._len = 0

		columns = self._columns = [
			("word_lower", "TEXT"),
			("word", "TEXT"),
		] + self.getExtraColumns()

		self._columnNames = ",".join(col[0] for col in columns)

		colDefs = ",".join(f"{col[0]} {col[1]}" for col in columns)
		self._con.execute(
			f"CREATE TABLE data ({colDefs})",
		)
		self._con.execute(
			f"CREATE INDEX sortkey ON data({self._orderBy});",
		)
		self._con.commit()

	@classmethod
	def getExtraColumns(cls) -> list[tuple[str, str]]:
		# list[(columnName, dataType)]
		return []

	def __len__(self) -> int:
		return self._len

	def append(self, item: Sequence[Any]) -> None:
		if self._cur is None or self._con is None:
			raise RuntimeError("db is closed")
		self._len += 1
		extraN = len(self._columns) - 1
		self._cur.execute(
			f"insert into data({self._columnNames}) values (?{', ?' * extraN})",
			[item[0].lower()] + list(item),
		)

	def sort(self) -> None:
		pass

	def close(self) -> None:
		if self._cur is None or self._con is None:
			return
		self._con.commit()
		self._cur.close()
		self._con.close()
		self._con = None
		self._cur = None

	def __del__(self) -> None:
		try:
			self.close()
		except AttributeError as e:
			log.error(str(e))

	def __iter__(self) -> Iterator[EntryType]:
		if self._cur is None:
			raise RuntimeError("db is closed")
		query = f"SELECT * FROM data ORDER BY {self._orderBy}"
		self._cur.execute(query)
		for row in self._cur:
			yield row[1:]


class IdxSqList(_BaseSqList):
	"""Idx Sq List."""

	@classmethod
	def getExtraColumns(cls) -> list[tuple[str, str]]:
		# list[(columnName, dataType)]
		return [
			("idx_block", "BLOB"),
		]


class SynSqList(_BaseSqList):
	"""Syn Sq List."""

	@classmethod
	def getExtraColumns(cls) -> list[tuple[str, str]]:
		# list[(columnName, dataType)]
		return [
			("entry_index", "INTEGER"),
		]
