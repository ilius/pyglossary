#
# Copyright © 2025 Saeed Rasooli <saeed.gnu@gmail.com> (ilius)
#
# This program is a free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 3, or (at your option)
# any later version.
#
# You can get a copy of GNU General Public License along this program
# But you can always get it from http://www.gnu.org/licenses/gpl.txt
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
"""
Low-level text and binary string utilities.

Covers UTF-8 repair (``fixUtf8``), bar-separated term lists (``joinByBar``,
``splitByBar``), tab/newline escaping for tabfile formats, CRC32 hex digests,
and small integer packing helpers used across readers and writers.

This module is used in plugins.
"""

from __future__ import annotations

import binascii
import logging
import re
import struct
import sys
from typing import AnyStr

__all__ = [
	"crc32hex",
	"escapeNRB",
	"escapeNTB",
	"excMessage",
	"fixUtf8",
	"fixUtf8Str",
	"joinByBar",
	"replacePostSpaceChar",
	"splitByBar",
	"splitByBarUnescapeNTB",
	"toStr",
	"uint32FromBytes",
	"uint32ToBytes",
	"uint64FromBytes",
	"uint64ToBytes",
	"uintFromBytes",
	"unescapeBar",
	"unescapeNRB",
	"unescapeNTB",
	"urlToPath",
]

log = logging.getLogger("pyglossary")

endFormat = "\x1b[0;0;0m"  # len=8


def toStr[AnyStr: (bytes, str)](s: AnyStr) -> str:
	if isinstance(s, bytes):
		return str(s, "utf-8")
	return str(s)


def fixUtf8[AnyStr: (bytes, str)](st: AnyStr) -> str:
	if isinstance(st, str):
		return st.encode("utf-8").replace(b"\x00", b"").decode("utf-8", "replace")
	return st.replace(b"\x00", b"").decode("utf-8", "replace")


def fixUtf8Str(st: str) -> str:
	return st.encode("utf-8").replace(b"\x00", b"").decode("utf-8", "replace")


pattern_n_us = re.compile(r"((?<!\\)(?:\\\\)*)\\n")
pattern_t_us = re.compile(r"((?<!\\)(?:\\\\)*)\\t")
pattern_r_us = re.compile(r"((?<!\\)(?:\\\\)*)\\r")
pattern_bar_us = re.compile(r"((?<!\\)(?:\\\\)*)\\\|")


def _splitByBar(st: str) -> list[str]:
	"""Split on unescaped ``|``, keeping escape sequences in each part."""
	if "\\" not in st:
		return st.split("|")
	chunks = st.split("|")
	parts: list[str] = []
	cur: list[str] = [chunks[0]]
	for chunk in chunks[1:]:
		prev = cur[-1]
		if prev and prev[-1] == "\\" and (len(prev) - len(prev.rstrip("\\"))) & 1:
			cur.append(chunk)
		else:
			parts.append(cur[0] if len(cur) == 1 else "|".join(cur))
			cur = [chunk]
	parts.append(cur[0] if len(cur) == 1 else "|".join(cur))
	return parts


def escapeNTB(st: str, bar: bool = False) -> str:
	"""Scapes Newline, Tab, Baskslash, and vertical Bar (if bar=True)."""
	st = st.replace("\\", "\\\\")
	st = st.replace("\t", r"\t")
	st = st.replace("\r", "")
	st = st.replace("\n", r"\n")
	if bar:
		st = st.replace("|", r"\|")
	return st  # noqa: RET504


def unescapeNTB(st: str, bar: bool = False) -> str:
	"""Unscapes Newline, Tab, Baskslash, and vertical Bar (if bar=True)."""
	st = pattern_n_us.sub("\\1\n", st)
	st = pattern_t_us.sub("\\1\t", st)
	if bar:
		st = pattern_bar_us.sub(r"\1|", st)
	st = st.replace("\\\\", "\\")  # probably faster than re.sub
	return st  # noqa: RET504


def splitByBarUnescapeNTB(st: str) -> list[str]:
	r"""
	Split by "|" (and not "\\|") then unescapes Newline (\\n),
	Tab (\\t), Baskslash (\\) and Bar (\\|) in each part
	returns a list.
	"""
	return [unescapeNTB(part, bar=True) for part in _splitByBar(st)]


def escapeBar(st: str) -> str:
	r"""Scapes vertical bar (\|)."""
	return st.replace("\\", "\\\\").replace("|", r"\|")


def unescapeBar(st: str) -> str:
	r"""Unscapes vertical bar (\|)."""
	# str.replace is probably faster than re.sub
	return pattern_bar_us.sub(r"\1|", st).replace("\\\\", "\\")


def splitByBar(st: str) -> list[str]:
	r"""
	Split by "|" (and not "\\|")
	then unescapes Baskslash (\\) and Bar (\\|) in each part.
	"""
	return [unescapeBar(part) for part in _splitByBar(st)]


def joinByBar(parts: list[str]) -> str:
	return "|".join(escapeBar(part) for part in parts)


def escapeNRB(st: str) -> str:
	r"""Scapes Newline, \\r, Baskslash."""
	st = st.replace("\\", "\\\\")
	st = st.replace("\r", r"\r")
	st = st.replace("\n", r"\n")
	return st  # noqa: RET504


def unescapeNRB(st: str) -> str:
	r"""Unscapes Newline, \r, Baskslash."""
	st = pattern_n_us.sub("\\1\n", st)
	st = pattern_r_us.sub("\\1\r", st)
	st = st.replace("\\\\", "\\")  # probably faster than re.sub
	return st  # noqa: RET504


# return a message string describing the current exception
def excMessage() -> str:
	i = sys.exc_info()
	if not i[0]:
		return ""
	return f"{i[0].__name__}: {i[1]}"


# ___________________________________________ #


def uint32ToBytes(n: int) -> bytes:
	return struct.pack(">I", n)


def uint64ToBytes(n: int) -> bytes:
	return struct.pack(">Q", n)


def uint32FromBytes(bs: bytes) -> int:
	value: int = struct.unpack(">I", bs)[0]
	return value


def uint64FromBytes(bs: bytes) -> int:
	value: int = struct.unpack(">Q", bs)[0]
	return value


def uintFromBytes(bs: bytes) -> int:
	n = 0
	for c in bs:
		n = (n << 8) + c
	return n


def crc32hex(bs: bytes) -> str:
	return struct.pack(">I", binascii.crc32(bs) & 0xFFFFFFFF).hex()


# ___________________________________________ #


def urlToPath(url: str) -> str:
	from urllib.parse import unquote, urlsplit

	# URLs pasted or dropped from a file manager may carry a trailing
	# line break (text/uri-list lines end with CRLF).
	url = url.rstrip("\r\n")
	if not url.lower().startswith("file:"):
		return unquote(url)
	try:
		parts = urlsplit(url)
	except ValueError:
		# malformed URL, eg file://[::1 with an unclosed IPv6 literal
		return unquote(url)
	path = parts.path
	# use netloc, not hostname: hostname lowercases UNC host names,
	# which may matter on case-sensitive POSIX mounts
	host = parts.netloc
	if re.fullmatch(r"[A-Za-z]:", host):
		# file://C:/path -> C:/path (drive letter parsed as host)
		path = host + path
	elif host and host.lower() != "localhost":
		path = f"//{host}{path}"
	elif re.match(r"^/[A-Za-z]:(/|$)", path):
		# Windows drive letter: file:///C:/path -> C:/path
		path = path[1:]
	# here convert html unicode symbols to utf-8 string:
	return unquote(path)


def replacePostSpaceChar(st: str, ch: str) -> str:
	return (
		st.replace(f" {ch}", ch)
		.replace(ch, f"{ch} ")
		.replace(f"{ch}  ", f"{ch} ")
		.removesuffix(" ")
	)
