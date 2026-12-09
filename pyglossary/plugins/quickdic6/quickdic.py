"""
QuickDic v6 core dictionary data structures.

Defines the in-memory QuickDic dictionary model with indexes, lemmas, and
definition blobs. Central type used by QuickDic reader and writer modules.
"""

from __future__ import annotations

import datetime as dt
import functools
from typing import TYPE_CHECKING

from pyglossary.core import log

from .commons import INDEX_TOKEN, EntryIndexTuple
from .comparator import Comparator

if TYPE_CHECKING:
	from .commons import IndexEntryType

	TokenType = tuple[str, str, int, int]
	RowType = tuple[int, int]

__all__ = ["QuickDic"]


class QuickDic:
	"""Quick Dic."""

	def __init__(  # noqa: PLR0913
		self,
		name: str,
		sources: list[tuple[str, int]],
		pairs: list[tuple[int, list[tuple[str, str]]]],
		texts: list[tuple[int, str]],
		htmls: list[tuple[int, str, str]],
		version: int = 6,
		indices: list[EntryIndexTuple] | None = None,
		created: dt.datetime | None = None,
	) -> None:
		self.name = name
		self.sources = sources
		self.pairs = pairs
		self.texts = texts
		self.htmls = htmls
		self.version = version
		self.indices = [] if indices is None else indices
		self.created = dt.datetime.now() if created is None else created

	def _init_tokens(
		self,
		comparator: Comparator,
		swap_flag: bool,
	) -> list[TokenType]:
		log.info("Initialize token list ...")
		tokens1 = [
			(pair[1 if swap_flag else 0], 0, idx)
			for idx, (_, pairs) in enumerate(self.pairs)
			for pair in pairs
		]
		if not swap_flag:
			tokens1.extend(
				[(title, 4, idx) for idx, (_, title, _) in enumerate(self.htmls)],
			)
		tokens1 = [(t.strip(), ttype, tidx) for t, ttype, tidx in tokens1]

		log.info("Normalize tokens ...")
		return [
			(t, comparator.normalize(t), ttype, tidx) for t, ttype, tidx in tokens1 if t
		]

	@staticmethod
	def _insert_synonyms(
		tokens: list[TokenType],
		comparator: Comparator,
		synonyms: dict[str, list[str]],
	) -> None:
		if not synonyms:
			return
		log.info(
			f"Insert synonyms into token list ({len(tokens)} entries) ...",
		)
		tokens.extend(
			[
				(s, comparator.normalize(s)) + t[2:]
				for t in tokens
				if t[0] in synonyms
				for s in synonyms[t[0]]
				if s
			],
		)

	@staticmethod
	def _sort_tokens(
		tokens: list[TokenType],
		comparator: Comparator,
	) -> None:
		log.info(f"Sort tokens with synonyms ({len(tokens)} entries) ...")
		key_fun = functools.cmp_to_key(comparator.compare)
		tokens.sort(key=lambda t: key_fun((t[0], t[1])))

	@staticmethod
	def _build_index(
		tokens: list[TokenType],
	) -> tuple[list[IndexEntryType], list[RowType]]:
		log.info("Build mid-layer index ...")
		rows: list[RowType] = []
		index_entries: list[IndexEntryType] = []
		for token, token_norm, ttype, tidx in tokens:
			prev_token = index_entries[-1][INDEX_TOKEN] if index_entries else ""
			html_indices: list[int]
			if prev_token == token:
				(
					token,  # noqa: PLW2901
					index_start,
					count,
					token_norm,  # noqa: PLW2901
					html_indices,
				) = index_entries.pop()
			else:
				i_entry = len(index_entries)
				index_start = len(rows)
				count = 0
				token_norm = "" if token == token_norm else token_norm  # noqa: PLW2901
				html_indices = []
				rows.append((1, i_entry))
			if ttype == 4:
				if tidx not in html_indices:
					html_indices.append(tidx)
			elif (ttype, tidx) not in rows[index_start + 1 :]:
				rows.append((ttype, tidx))
				count += 1
			index_entries.append(
				(token, index_start, count, token_norm, html_indices),
			)
		return index_entries, rows

	def add_index(  # noqa: PLR0913
		self,
		short_name: str,
		long_name: str,
		iso: str,
		normalizer_rules: str,
		synonyms: dict[str, list[str]] | None = None,
	) -> None:
		swap_flag = False
		comparator = Comparator(iso, normalizer_rules, self.version)

		synonyms = synonyms or {}
		n_synonyms = sum(len(v) for v in synonyms.values())
		log.info(f"Adding an index for {iso} with {n_synonyms} synonyms ...")

		# since we don't tokenize, the stop list is always empty
		stop_list: list[str] = []
		if self.indices is None:
			self.indices = []

		tokens = self._init_tokens(comparator, swap_flag)
		self._insert_synonyms(tokens, comparator, synonyms)
		self._sort_tokens(tokens, comparator)
		index_entries, rows = self._build_index(tokens)

		# the exact meaning of this parameter is unknown,
		# and it seems to be ignored by readers
		main_token_count = len(index_entries)

		self.indices.append(
			EntryIndexTuple(
				short_name,
				long_name,
				iso,
				normalizer_rules,
				swap_flag,
				main_token_count,
				index_entries,
				stop_list,
				rows,
			),
		)
