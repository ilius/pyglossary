"""Helpers for splitting and joining DICT.org source headword lists."""

from __future__ import annotations

__all__ = ["joinHeadwords", "splitHeadwords"]


def splitHeadwords(st: str, separator: str) -> list[str]:
	if not separator:
		return [st]

	parts: list[str] = []
	current: list[str] = []
	i = 0
	sep_len = len(separator)
	while i < len(st):
		if st.startswith(separator, i):
			backslashes = 0
			for char in reversed(current):
				if char == "\\":
					backslashes += 1
				else:
					break
			if backslashes % 2:
				current.pop()
				current.extend(separator)
			else:
				parts.append("".join(current))
				current = []
			i += sep_len
		else:
			current.append(st[i])
			i += 1
	parts.append("".join(current))
	return [part.replace("\\\\", "\\") for part in parts]


def joinHeadwords(terms: list[str], separator: str) -> str:
	if not separator:
		if len(terms) == 1:
			return terms[0]
		raise ValueError("term_sep cannot be empty with alternates")
	return separator.join(
		term.replace("\\", "\\\\").replace(separator, "\\" + separator) for term in terms
	)
