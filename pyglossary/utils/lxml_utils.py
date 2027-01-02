"""
Helpers for streaming lxml trees.

Contains the sibling-cleanup helper used by ``iterparse`` based readers to
release elements that have already been processed, a helper to remove an
element while keeping the text that follows it, and a helper to get the text of
a translation segment without its native codes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
	from pyglossary.stubs.lxml_types import Element


__all__ = ["drop_previous_siblings", "remove_keep_tail", "segment_text"]

# TMX and XLIFF 1.2 inline elements that hold native codes, not text
_NATIVE_CODE_TAGS = frozenset({"bpt", "ept", "it", "ph", "ut"})


def drop_previous_siblings(elem: Element) -> None:
	"""Delete all preceding siblings of an element to free memory."""
	parent = elem.getparent()
	if parent is None:
		return
	while elem.getprevious() is not None:
		del parent[0]


def remove_keep_tail(elem: Element) -> None:
	"""
	Remove an element from its parent while keeping its tail text.

	Whitespace-only tails are dropped. Otherwise the tail is appended to the
	previous sibling's tail, or to the parent's text; if neither has visible
	text, the tail is left-stripped and used as the parent's text.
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


def segment_text(elem: Element) -> str:
	"""
	Return the text of a TMX or XLIFF segment, including its inline elements.

	The content of elements that hold native codes (such as ``<ph>``) and of
	comments is skipped, but the text that follows them is kept.
	"""
	parts = [elem.text or ""]
	for child in elem:
		# the tag of a comment or processing instruction is not a string
		if (
			isinstance(child.tag, str)
			and child.tag.rpartition("}")[2] not in _NATIVE_CODE_TAGS
		):
			parts.append(segment_text(child))
		parts.append(child.tail or "")
	return "".join(parts)
