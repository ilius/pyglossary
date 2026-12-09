"""
Helpers for internal entry links.

PyGlossary uses ``entry://`` as the canonical scheme for links to another
headword. ``bword://`` is accepted as a legacy alias on input and converted by
writers that need a native scheme.
"""

from __future__ import annotations

__all__ = [
	"ENTRY_SCHEME",
	"LEGACY_SCHEME",
	"is_entry_link",
	"strip_entry_links",
	"to_entry_links",
	"to_legacy_links",
]

ENTRY_SCHEME = "entry://"
LEGACY_SCHEME = "bword://"


def is_entry_link(href: str) -> bool:
	"""Return whether ``href`` uses the canonical or legacy entry scheme."""
	return href.startswith((ENTRY_SCHEME, LEGACY_SCHEME))


def to_entry_links(text: str) -> str:
	"""Convert legacy ``bword://`` links to canonical ``entry://`` links."""
	return text.replace(LEGACY_SCHEME, ENTRY_SCHEME)


def to_legacy_links(text: str) -> str:
	"""Convert canonical ``entry://`` links to legacy ``bword://`` links."""
	return text.replace(ENTRY_SCHEME, LEGACY_SCHEME)


def strip_entry_links(text: str) -> str:
	"""Remove the scheme from canonical and legacy entry links."""
	return text.replace(ENTRY_SCHEME, "").replace(LEGACY_SCHEME, "")
