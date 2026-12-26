"""
Shared helper functions for PyGlossary UI backends.

Provides path and text escaping helpers used only by the graphical and
terminal user interfaces.
"""

from __future__ import annotations

import os
import re
from os.path import isabs, join

__all__ = [
	"abspath2",
	"escapeNRB",
	"localFileUrlToPath",
	"unescapeNRB",
]

pattern_n_us = re.compile(r"((?<!\\)(?:\\\\)*)\\n")
pattern_r_us = re.compile(r"((?<!\\)(?:\\\\)*)\\r")


def abspath2(path: str) -> str:
	"""
	Return an absolute path, but without normalization.
	Because os.path.abspath does normalize.
	"""
	path = os.fspath(path)
	if not isabs(path):
		path = join(os.getcwd(), path)
	return path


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


def localFileUrlToPath(url: str) -> str:
	from urllib.parse import unquote, urlsplit

	# URLs pasted or dropped from a file manager may carry a trailing
	# line break (text/uri-list lines end with CRLF).
	url = url.rstrip("\r\n")
	if not url.lower().startswith("file:"):
		# Single-letter schemes are Windows drive paths, not remote URLs.
		if re.match(r"^[A-Za-z][A-Za-z0-9+.-]+:", url):
			raise ValueError(f"not a local file URL: {url!r}")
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
