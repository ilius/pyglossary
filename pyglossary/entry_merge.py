"""
Merge glossary entries that share the same headword.

Combines duplicate plaintext entries into one HTML definition, optionally
transforming XDXF fragments and wrapping multi-term entries. Invoked from the
entry-filter pipeline when ``merge``-style options are enabled.
"""

from __future__ import annotations

import html
from typing import TYPE_CHECKING

from .entry import Entry
from .xdxf.py_transform import XdxfTransformer

if TYPE_CHECKING:
	from collections.abc import Iterator

	from .stubs.glossary_types import EntryType

__all__ = ["mergePlaintextEntriesWithSameHeadword"]

_xdxfTr: XdxfTransformer | None = None


def xdxf_transform(text: str) -> str:
	global _xdxfTr
	if _xdxfTr is None:
		# if self._xsl:
		# 	self._xdxfTr = XslXdxfTransformer(encoding="utf-8")
		# 	return
		_xdxfTr = XdxfTransformer(encoding="utf-8")

	return _xdxfTr.transformByInnerString(text)


def getHtmlDefi(entry: EntryType) -> str:
	if entry.defiFormat == "m":
		return f"<pre>{html.escape(entry.defi, quote=False)}</pre>"
	if entry.defiFormat == "x":
		return xdxf_transform(entry.defi)
	# now assume it's html
	defi = entry.defi
	if len(entry.l_term) > 1:
		defi = (
			"".join(
				f"<b>{html.escape(term, quote=False)}</b><br/>" for term in entry.l_term
			)
			+ defi
		)
	return defi


def mergeHtmlEntriesWithSameHeadword(
	entryIter: Iterator[EntryType],
) -> Iterator[EntryType]:
	try:
		last: EntryType | None = next(entryIter)
	except StopIteration:
		return
	assert last is not None
	last.detectDefiFormat()
	for entry in entryIter:
		if entry.isData():
			if last is not None:
				yield last
				last = None
			yield entry
			continue

		entry.detectDefiFormat()

		if last is None:
			last = entry
			continue
		if last.isData():
			yield last
			last = entry
			continue
		if entry.l_term[0] != last.l_term[0]:
			yield last
			last = entry
			continue

		defi = getHtmlDefi(last) + "\n<hr>\n" + getHtmlDefi(entry)

		last = Entry(
			entry.l_term[0],
			defi,
			defiFormat="h",
		)

	if last is not None:
		yield last


def mergePlaintextEntriesWithSameHeadword(
	entryIter: Iterator[EntryType],
) -> Iterator[EntryType]:
	try:
		last: EntryType | None = next(entryIter)
	except StopIteration:
		return
	for entry in entryIter:
		if entry.isData():
			if last is not None:
				yield last
				last = None
			yield entry
			continue

		if last is None:
			last = entry
			continue
		if last.isData():
			yield last
			last = entry
			continue
		if entry.l_term[0] != last.l_term[0]:
			yield last
			last = entry
			continue

		defi = (
			last.defi
			+ "\n\n"
			+ "-" * 40
			+ "\n"
			+ ", ".join(entry.l_term)
			+ "\n"
			+ entry.defi
		)

		last = Entry(
			entry.l_term[0],
			defi,
			defiFormat="m",
		)

	if last is not None:
		yield last
