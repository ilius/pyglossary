"""
Helpers for streaming lxml trees.

Contains the sibling-cleanup helper used by ``iterparse`` based readers to
release elements that have already been processed, and a helper to remove an
element without the text that follows it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
	from pyglossary.stubs.lxml_types import Element


__all__ = ["drop_previous_siblings", "remove_keep_tail"]


def drop_previous_siblings(elem: Element) -> None:
	"""Delete all preceding siblings of an element to free memory."""
	parent = elem.getparent()
	if parent is None:
		return
	while elem.getprevious() is not None:
		del parent[0]


def remove_keep_tail(elem: Element) -> None:
	"""
	Remove an element from its parent, but keep the text that follows it.

	Whitespace is dropped if there is no other text, or nothing before it.
	"""
	parent = elem.getparent()
	if parent is None:
		return
	tail = elem.tail or ""
	if tail.strip():
		previous = elem.getprevious()
		if previous is not None:
			previous.tail = (previous.tail or "") + tail
		elif parent.text and parent.text.strip():
			parent.text += tail
		else:
			parent.text = tail.lstrip()
	parent.remove(elem)
