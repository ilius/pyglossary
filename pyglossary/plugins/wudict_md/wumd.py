# Copyright (C) 2026 glowinthedark
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""
wudict markdown (WUDICT-MARKDOWN.md), independent of pyglossary.

A port of wudict's Go implementation (internal/format/wmd): it writes what Go
writes, byte for byte, and reads the entries Go reads; conformance.py checks it
against the Go code. HTML is tokenized and parsed as golang.org/x/net/html does
it, markdown by markdown-it-py (CommonMark and tables).
"""

from __future__ import annotations

import bisect
import codecs
import gzip
import io
import operator
import re
import string
import sys
import tempfile
import unicodedata
import zlib
from array import array
from html.entities import html5
from typing import TYPE_CHECKING, Any
from urllib.parse import quote, unquote_to_bytes

from pyglossary.utils.link_utils import ENTRY_SCHEME

if TYPE_CHECKING:
	from collections.abc import Callable, Collection, Iterable, Iterator
	from typing import IO, Self

	from markdown_it import MarkdownIt
	from markdown_it.token import Token

__all__ = [
	"CHUNK_SIZE",
	"MAX_MARKDOWN",
	"CleanError",
	"Document",
	"FormatError",
	"clean_body",
	"decode",
	"field_key",
	"heading_esc",
	"html_body",
	"read_file",
	"read_text",
	"repair_name",
]


class FormatError(Exception):
	"""A file this reader does not read (§8: E-format, E-version)."""

	def __init__(self, code: str, msg: str) -> None:
		super().__init__(f"wudict markdown: {code}: {msg}")
		self.code = code


class CleanError(Exception):
	"""A body `clean` mode cannot write (R6.8)."""

	def __init__(self, construct: str, reason: str) -> None:
		super().__init__(f"{construct} cannot be written as clean markdown: {reason}")


# ---------------------------------------------------------------------------
# Text, as Go's primitives see it

# unicode.IsSpace: str.isspace() without \x1c-\x1f.
_GO_SPACE = (
	"\t\n\v\f\r \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007"
	"\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000"
)
_GO_FIELD = re.compile(f"[^{_GO_SPACE}]+")
_HSPACE = " \t\n\r\f"  # HTML whitespace
_HFIELD = re.compile("[^ \t\n\r\f]+")
_SURROGATES = re.compile("[\ud800-\udfff]")
_ESC = {
	ord("&"): "&amp;",
	ord("'"): "&#39;",
	ord("<"): "&lt;",
	ord(">"): "&gt;",
	ord('"'): "&#34;",
}
_XNET_ESC = _ESC | {ord("\r"): "&#13;"}


def go_fields(s: str) -> list[str]:
	"""strings.Fields."""
	return _GO_FIELD.findall(s)


def go_trim_space(s: str) -> str:
	"""strings.TrimSpace."""
	return s.strip(_GO_SPACE)


def squash(s: str) -> str:
	"""HTML whitespace runs as one space, trimmed."""
	return " ".join(_HFIELD.findall(s))


def go_html_escape(s: str) -> str:
	"""html.EscapeString."""
	return s.translate(_ESC)


def fold_eq_prefix(s: str, p: str) -> bool:
	"""Whether s starts with the lowercase ASCII p, ASCII case ignored."""
	h = s[: len(p)]
	return h.isascii() and h.lower() == p


def ascii_lower(s: str) -> str:
	return s.lower() if s.isascii() else re.sub("[A-Z]+", lambda m: m[0].lower(), s)


def go_lower(s: str) -> str:
	"""strings.ToLower: rune by rune, so a capital dotted I is i, a sigma never final."""
	return s.lower() if s.isascii() else "".join(c.lower()[0] for c in s)


def valid_text(s: str) -> str:
	"""
	R2.1 on a body: each byte of invalid UTF-8 (here a lone surrogate) and
	NUL become U+FFFD.
	"""
	return _SURROGATES.sub("\ufffd", s).replace("\x00", "\ufffd")


# ---------------------------------------------------------------------------
# Lookup links (R5) and destinations (R6.9)


def _pct(m: re.Match[str]) -> str:
	return "".join(f"%{b:02X}" for b in m[0].encode())


_TARGET_ENC = re.compile("[%#\x00-\x1f\x7f]|^@")
_PATH_ENC = re.compile("[%#?\x00-\x1f\x7f]")
_FRAG_ENC = re.compile("[%\x00-\x1f\x7f]")
_BAD_PCT = re.compile("%(?![0-9A-Fa-f]{2})")
_URL_SAFE = "!#$%&'()*+,/:;=?@"  # with quote()'s own, every byte a renderer keeps


def enc_target(s: str) -> str:
	"""R5.1: `%`, `#`, controls and a leading `@` percent-encoded."""
	return _TARGET_ENC.sub(_pct, s)


def dec(s: str) -> str:
	"""R5.2: percent-decoding to UTF-8, all or nothing."""
	if "%" not in s or _BAD_PCT.search(s):
		return s
	try:
		return unquote_to_bytes(s).decode()
	except UnicodeDecodeError:
		return s


def canon_ref(ref: str) -> str:
	"""htmlref.CanonRef: `bword:` and `entry://@` respelled (R6.5)."""
	if fold_eq_prefix(ref, "bword:"):
		rest = ref[6:].removeprefix("//")
	elif fold_eq_prefix(ref, "entry://@"):
		rest = ref[8:]
	else:
		return ref
	return ("entry:" if rest.startswith("@") else ENTRY_SCHEME) + rest


def clean_ref(ref: str) -> str:
	"""htmlref.Clean: `href=x.ogg"` is x.ogg."""
	return ref.strip(" \t\n\r\f\v").rstrip("\"'`").strip(" \t\n\r\f\v")


def lookup_rest(href: str) -> str | None:
	"""The target and fragment of a lookup link (R5.2), or None."""
	for p in ("entry:", "bword:", "d:", "x:"):
		if fold_eq_prefix(href, p):
			rest = href[len(p) :]
			return rest[2:] if len(p) > 2 and rest.startswith("//") else rest
	return None


def scheme_ref(v: str) -> bool:
	"""Whether v starts with a URL scheme."""
	return re.match("[A-Za-z][A-Za-z0-9+.-]*:", v) is not None


def entry_ref(rest: str) -> str:
	"""The canonical lookup link to target[#fragment] (R6.9)."""
	target, sep, frag = rest.partition("#")
	if len(target) > 1 and target[0] == "@":
		out = "entry:@" + enc_target(dec(target[1:]))
	else:
		out = ENTRY_SCHEME + enc_target(dec(target).strip(" \t"))
	return out + "#" + _FRAG_ENC.sub(_pct, dec(frag)) if sep else out


# dict.IsAssetName: an href with one of these extensions names a file, any
# other relative href a headword (R5.4).
_ASSET_EXT = frozenset((
	".css", ".js", ".html", ".htm", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg",
	".bmp", ".ico", ".avif", ".mp3", ".ogg", ".oga", ".wav", ".spx", ".m4a", ".opus",
	".flac", ".aac", ".mp4", ".webm", ".ogv", ".mov", ".m4v", ".3gp", ".avi", ".wmv",
	".mkv", ".mpg", ".mpeg", ".asf", ".flv", ".pcx", ".dcx", ".wmf", ".emf", ".tif",
	".tiff", ".pdf", ".woff", ".woff2", ".ttf", ".otf", ".eot", ".json", ".xml", ".txt",
))  # fmt: skip
_QUERY = re.compile("[?#]")


def is_asset_name(ref: str) -> bool:
	seg = _QUERY.split(ref, maxsplit=1)[0].rpartition("/")[2]
	i = seg.rfind(".")
	return i >= 0 and seg[i:].lower() in _ASSET_EXT


def cross_ref(v: str) -> str | None:
	"""The lookup link a relative link href stands for (R5.4), or None."""
	v = v.strip(_HSPACE)
	if not v or v[0] in "#?/" or scheme_ref(v) or is_asset_name(v):
		return None
	if fold_eq_prefix(v, "res/") or fold_eq_prefix(v, "assets/"):
		return None
	if not dec(v.partition("#")[0]).strip(" \t"):
		return None
	return entry_ref(v)


def link_target(v: str) -> str:
	"""The canonical form of a link or media destination (R6.9)."""
	v = v.strip(_HSPACE)
	rest = lookup_rest(v)
	if rest is not None:
		return entry_ref(rest)
	if fold_eq_prefix(v, "sound://") or fold_eq_prefix(v, "file://"):
		v = v[v.index("//") + 2 :]
	if scheme_ref(v) or v.startswith("//"):
		return quote(v, safe=_URL_SAFE)
	m = _QUERY.search(v)
	path, suffix = (v[: m.start()], v[m.start() :]) if m else (v, "")
	return _PATH_ENC.sub(_pct, dec(path)) + quote(suffix, safe=_URL_SAFE)


def link_href(n: Node) -> str:
	"""The canonical destination of a link, "" when it has none."""
	href = n.attr("href") or ""
	ref = cross_ref(href)
	return ref if ref is not None else link_target(href)


def dest(v: str) -> str:
	"""A markdown link destination."""
	if v and not any(c <= " " or c == "\x7f" for c in v):
		return (
			v.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
			.replace("<", "\\<").replace("&", "\\&")
		)  # fmt: skip
	v = (
		v.replace("\\", "\\\\")
		.replace("<", "\\<")
		.replace(">", "\\>")
		.replace("&", "\\&")
	)
	return "<" + v.replace("\n", "%0A").replace("\r", "%0D") + ">"


# ---------------------------------------------------------------------------
# HTML tokens, as golang.org/x/net/html's Tokenizer cuts them

_REF = re.compile(r"&(?:#[xX]([0-9A-Fa-f]+)|#([0-9]+)|([A-Za-z0-9]+))(;?)")
_CP1252 = {x: bytes((x,)).decode("cp1252", "ignore") or chr(x) for x in range(0x80, 0xA0)}


def _unescape_numeric(hexa: str | None, deci: str | None) -> str:
	if hexa:
		x = int(hexa, 16)
	else:
		assert deci is not None
		x = int(deci)
	if 0x80 <= x <= 0x9F:
		return _CP1252[x]
	if x == 0 or 0xD800 <= x <= 0xDFFF or x > 0x10FFFF:
		return "\ufffd"
	return chr(x)


def _unescape_name(name: str, semi: str, attr: bool, tail: str) -> str | None:
	if attr and not semi and tail == "=":
		return None
	if (c := html5.get(name + semi)) is not None:
		return c
	if attr:
		return None
	for j in range(min(len(name + semi) - 1, 6), 1, -1):
		if (c := html5.get(name[:j])) is not None:
			return c + name[j:] + semi
	return None


def unescape(s: str, attr: bool = False) -> str:
	"""Character references in text or, attr, an attribute value."""
	if "&" not in s:
		return s

	def ref(m: re.Match[str]) -> str:
		hexa, deci, name, semi = m.groups()
		if name is None:
			return _unescape_numeric(hexa, deci)
		tail = m.string[m.end() : m.end() + 1]
		c = _unescape_name(name, semi, attr, tail)
		return m[0] if c is None else c

	return _REF.sub(ref, s)


def newlines(s: str) -> str:
	return s.replace("\r\n", "\n").replace("\r", "\n")


START, END, TEXT, COMMENT, DOCTYPE, ERROR = range(6)
_RAW_TEXT = frozenset((
	"iframe", "noembed", "noframes", "noscript", "plaintext", "script", "style",
	"textarea", "title", "xmp",
))  # fmt: skip
_RCDATA = frozenset(("textarea", "title"))
_TOKEN = re.compile("<[A-Za-z!?/]")
_HSPACES = re.compile("[ \t\n\r\f]*")
_TAG_NAME = re.compile("[^ \t\n\r\f/>]*")
# An attribute: its name (a leading `=` is part of it), and a value double
# quoted (and its closing quote), single quoted (and its), or unquoted.
_ATTR = re.compile(
	"([^ \t\n\r\f/>][^ \t\n\r\f/>=]*)[ \t\n\r\f]*"
	"(?:=[ \t\n\r\f]*(?:\"([^\"]*)(\"?)|'([^']*)('?)|([^ \t\n\r\f>]*)))?"
)
_COMMENT_OPEN_END = re.compile("-*>")  # <!-->, <!--->
_COMMENT_END = re.compile("--!?>")
_RAW_END = {
	t: re.compile(f"</{t}[ \t\n\r\f/>]", re.IGNORECASE | re.ASCII) for t in _RAW_TEXT
}

_SCRIPT = (
	re.compile("<!--|</script[ \t\n\r\f/>]", re.IGNORECASE | re.ASCII),
	re.compile(
		"--!?>|</script[ \t\n\r\f/>]|<script[ \t\n\r\f/>]|<(?![/A-Za-z])",
		re.IGNORECASE | re.ASCII,
	),
	re.compile("--!?>|</script[ \t\n\r\f/>]", re.IGNORECASE | re.ASCII),
)


class Tok:
	"""
	A token: its kind, s[start:end], and for a tag its name, attributes (a
	start tag's) and self-closing flag. A TEXT token's name is the raw-text
	element holding it.
	"""

	__slots__ = ("attrs", "end", "kind", "name", "self_closing", "start")

	def __init__(  # noqa: PLR0913
		self,
		kind: int,
		start: int,
		end: int,
		name: str = "",
		attrs: list[tuple[str, str]] | None = None,
		self_closing: bool = False,
	) -> None:
		self.kind, self.start, self.end = kind, start, end
		self.name, self.self_closing = name, self_closing
		self.attrs: list[tuple[str, str]] = attrs or []


def _tag_attr(m: re.Match[str]) -> tuple[str, str, int]:
	key = ascii_lower(m[1])
	g = 2 if m[2] is not None else 4 if m[4] is not None else 6
	v = m[g] or ""
	if "&" in v or "\r" in v:
		v = unescape(newlines(v), attr=True)
	vend = m.end(g) if m[g] is not None else m.end(1)
	return key, v, vend


def _tag(s: str, i: int) -> tuple[int, str, list[tuple[str, str]], int] | None:
	"""
	Read a tag as x/net/html does, from its name at s[i]: its end, name,
	attributes (the first of each name) and the end of the last one's value;
	None at EOF.
	"""
	n = len(s)
	m_name = _TAG_NAME.match(s, i)
	assert m_name is not None
	k = m_name.end()
	name = ascii_lower(s[i:k])
	attrs: list[tuple[str, str]] = []
	seen: set[str] = set()
	vend = -1
	hsp = _HSPACES.match(s, k)
	assert hsp is not None
	k = hsp.end()
	while k < n:
		c = s[k]
		if c == ">":
			return k + 1, name, attrs, vend
		if c == "/":
			hsp = _HSPACES.match(s, k + 1)
			assert hsp is not None
			k = hsp.end()
			continue
		m = _ATTR.match(s, k)
		assert m is not None
		k = m.end()
		unclosed_quote = (m[3] is not None and not m[3]) or (
			m[5] is not None and not m[5]
		)
		if k >= n or unclosed_quote:  # EOF, or an unclosed quote
			return None
		key, v, vd = _tag_attr(m)
		if key not in seen:
			seen.add(key)
			attrs.append((key, v))
			vend = vd
		hsp = _HSPACES.match(s, k)
		assert hsp is not None
		k = hsp.end()
	return None


def _script_end(s: str, i: int) -> int:
	state = 0
	while m := _SCRIPT[state].search(s, i):
		t = m[0]
		if t == "<!--":
			state, i = 1, m.end() - 2  # its dashes may end it: <!-->
		elif t == "--!>":
			i = m.end()
		elif t in {"-->", "<"}:
			state, i = 0, m.end()
		elif t[1] != "/":
			state, i = 2, m.end()
		elif state == 2:
			state, i = 1, m.end()
		else:
			return m.start()
	return len(s)


def _close_angle(s: str, i: int) -> int:
	k = s.find(">", i)
	return len(s) if k < 0 else k + 1


def _token_slash(s: str, j: int, n: int) -> Iterator[Tok]:
	c = s[j + 2 : j + 3]
	if not c:
		yield Tok(TEXT, j, n)
		return
	if c == ">":
		i = j + 3
		yield Tok(COMMENT, j, i)
		return
	if c.isascii() and c.isalpha():
		t = _tag(s, j + 2)
		if t is None:
			yield Tok(ERROR, j, n)
			return
		i = t[0]
		yield Tok(END, j, i, t[1])
		return
	i = _close_angle(s, j + 2)
	yield Tok(COMMENT, j, i)


def _token_bang(s: str, j: int, n: int) -> Iterator[Tok]:
	if s.startswith("<!--", j):
		e = _COMMENT_OPEN_END.match(s, j + 4) or _COMMENT_END.search(s, j + 4)
		i = e.end() if e else n
		yield Tok(COMMENT, j, i)
		return
	i = _close_angle(s, j + 2)
	doctype = s[j + 2 : j + 9].isascii() and s[j + 2 : j + 9].lower() == "doctype"
	yield Tok(DOCTYPE if doctype else COMMENT, j, i)


def _raw_end(s: str, name: str, i: int, n: int) -> int:
	if name == "plaintext":
		return n
	if name == "script":
		return _script_end(s, i)
	e = _RAW_END[name].search(s, i)
	return e.start() if e else n


def _token_start(
	s: str, j: int, n: int, plain: Callable[[], bool] | None
) -> Iterator[Tok]:
	t = _tag(s, j + 1)
	if t is None:
		yield Tok(ERROR, j, n)
		return
	i, name, attrs, vend = t
	sc = s[i - 2] == "/" and (not attrs or i - 2 != vend - 1)
	yield Tok(START, j, i, name, attrs, sc)
	if name in _RAW_TEXT and not (plain and plain()):
		e = _raw_end(s, name, i, n)
		if e > i:
			yield Tok(TEXT, i, e, name)


def _token_at(s: str, j: int, n: int, plain: Callable[[], bool] | None) -> Iterator[Tok]:
	c = s[j + 1]
	if c == "/":
		yield from _token_slash(s, j, n)
		return
	if c == "!":
		yield from _token_bang(s, j, n)
		return
	if c == "?":
		i = _close_angle(s, j + 2)
		yield Tok(COMMENT, j, i)
		return
	yield from _token_start(s, j, n, plain)


def tokens(s: str, plain: Callable[[], bool] | None = None) -> Iterator[Tok]:
	"""
	The tokens of s, as x/net/html cuts them. plain() is a tree builder
	saying the raw-text element just started is not one (foreign content).
	"""
	n, i = len(s), 0
	while i < n:
		m = _TOKEN.search(s, i)
		if m is None:
			yield Tok(TEXT, i, n)
			return
		j = m.start()
		if j > i:
			yield Tok(TEXT, i, j)
		for tok in _token_at(s, j, n, plain):
			i = tok.end
			yield tok


# ---------------------------------------------------------------------------
# The tree x/net/html's ParseFragment (context <div>) builds, as far as the
# writer depends on it


MAX_OPEN = 512  # x/net/html refuses more open elements, its root included


class ParseError(Exception):
	"""HTML x/net/html does not parse."""


class Node:
	__slots__ = ("attrs", "children", "data", "kind", "parent", "tag")

	def __init__(
		self,
		kind: str,
		tag: str = "",
		attrs: list[tuple[str, str]] | None = None,
		data: str = "",
	) -> None:
		self.kind, self.tag, self.data = kind, tag, data
		self.attrs: list[tuple[str, str]] = attrs or []
		self.children: list[Node] = []
		self.parent: Node | None = None

	def attr(self, key: str) -> str | None:
		for k, v in self.attrs:
			if k == key:
				return v
		return None


# A foreign (SVG, MathML) element is `svg` or `math`, or `#svg-` or `#math-`
# and its name, so no HTML rule matches it by name.
def _foreign(n: Node) -> bool:
	return n.tag in {"svg", "math"} or n.tag.startswith(("#svg-", "#math-"))


def _integration(n: Node, tag: str | None) -> bool:
	"""
	A token that is HTML inside foreign element n: a start tag (tag) in an
	integration point, text (None) in an HTML one.
	"""
	if n.tag in {"#svg-foreignobject", "#svg-desc", "#svg-title"}:
		return True
	if n.tag in {"#math-mi", "#math-mo", "#math-mn", "#math-ms", "#math-mtext"}:
		return tag is not None and tag not in {"mglyph", "malignmark"}
	if n.tag == "#math-annotation-xml":
		enc = (n.attr("encoding") or "").lower()
		return tag == "svg" or enc in {"text/html", "application/xhtml+xml"}
	return False


_VOID = frozenset((
	"area", "base", "basefont", "bgsound", "br", "col", "embed", "frame", "hr", "img",
	"input", "keygen", "link", "meta", "param", "source", "track", "wbr",
))  # fmt: skip
_P_CLOSERS = frozenset((
	"address", "article", "aside", "blockquote", "center", "details", "dialog", "dir",
	"div", "dl", "fieldset", "figcaption", "figure", "footer", "form", "h1", "h2", "h3",
	"h4", "h5", "h6", "header", "hgroup", "hr", "main", "menu", "nav", "ol", "p", "pre",
	"search", "section", "summary", "table", "ul", "listing", "plaintext", "xmp", "li",
	"dd", "dt",
))  # fmt: skip
_HEADINGS = frozenset(("h1", "h2", "h3", "h4", "h5", "h6"))
_SPECIAL = frozenset((
	"address", "applet", "area", "article", "aside", "base", "basefont", "bgsound",
	"blockquote", "body", "br", "button", "caption", "center", "col", "colgroup", "dd",
	"details", "dir", "div", "dl", "dt", "embed", "fieldset", "figcaption", "figure",
	"footer", "form", "frame", "frameset", "h1", "h2", "h3", "h4", "h5", "h6", "head",
	"header", "hgroup", "hr", "html", "iframe", "img", "input", "keygen", "li", "link",
	"listing", "main", "marquee", "menu", "meta", "nav", "noembed", "noframes",
	"noscript", "object", "ol", "p", "param", "plaintext", "pre", "script", "section",
	"select", "source", "style", "summary", "table", "tbody", "td", "template",
	"textarea", "tfoot", "th", "thead", "title", "tr", "track", "ul", "wbr", "xmp",
	"#root", "#math-mi", "#math-mo", "#math-mn", "#math-ms", "#math-mtext",
	"#math-annotation-xml", "#svg-foreignobject", "#svg-desc", "#svg-title",
))  # fmt: skip
# What ends a scope: the default one, and those of list items, buttons, tables.
_SCOPE = frozenset((
	"applet", "caption", "html", "table", "td", "th", "marquee", "object", "template",
	"select", "#root", "#math-mi", "#math-mo", "#math-mn", "#math-ms", "#math-mtext",
	"#math-annotation-xml", "#svg-foreignobject", "#svg-desc", "#svg-title",
))  # fmt: skip
_LIST_SCOPE = _SCOPE | {"ol", "ul"}
_BUTTON_SCOPE = _SCOPE | {"button"}
_TABLE_SCOPE = frozenset(("html", "table", "template", "#root"))
# End tags that close an element in scope (WHATWG "in body").
_CLOSE_BLOCK = frozenset((
	"address", "article", "aside", "blockquote", "button", "center", "details", "dialog",
	"dir", "div", "dl", "fieldset", "figcaption", "figure", "footer", "header", "hgroup",
	"listing", "main", "menu", "nav", "ol", "pre", "search", "section", "select",
	"summary", "ul", "dd", "dt",
))  # fmt: skip
_TABLE_CTX = frozenset(("table", "tbody", "thead", "tfoot", "tr"))
_TBODY = ("tbody", "thead", "tfoot")
_TABLE_MODE = frozenset(("table", "tbody", "thead", "tfoot", "tr", "td", "th", "caption"))
_TABLE_END = _TABLE_MODE | {"col", "colgroup"}
_TABLE_OK = frozenset((
	"caption", "colgroup", "col", "tbody", "thead", "tfoot", "tr", "td", "th", "script",
	"style", "template", "form",
))  # fmt: skip
_TABLE_PART = frozenset(
	("tr", "td", "th", "tbody", "thead", "tfoot", "caption", "col", "colgroup")
)
_FORMATTING = frozenset((
	"a", "b", "big", "code", "em", "font", "i", "nobr", "s", "small", "strike", "strong",
	"tt", "u",
))  # fmt: skip
_MARKER_TAGS = frozenset(
	("td", "th", "caption", "marquee", "object", "applet", "template")
)
# Start tags inserted without reconstructing the active formatting elements.
_NO_RECONSTRUCT = (_P_CLOSERS - {"xmp"}) | frozenset((
	"caption", "col", "colgroup", "tbody", "td", "tfoot", "th", "thead", "tr",
	"textarea", "iframe", "noembed", "noframes", "noscript", "script", "style",
	"template", "title", "base", "basefont", "bgsound", "link", "meta", "param",
	"source", "track", "rb", "rtc", "rp", "rt",
))  # fmt: skip
_IMPLIED_END = frozenset(
	("dd", "dt", "li", "optgroup", "option", "p", "rb", "rp", "rt", "rtc")
)
# Start tags that end foreign content.
_BREAKOUT = frozenset((
	"b", "big", "blockquote", "body", "br", "center", "code", "dd", "div", "dl", "dt",
	"em", "embed", "h1", "h2", "h3", "h4", "h5", "h6", "head", "hr", "i", "img", "li",
	"listing", "menu", "meta", "nobr", "ol", "p", "pre", "ruby", "s", "small", "span",
	"strong", "strike", "sub", "sup", "table", "tt", "u", "ul", "var",
))  # fmt: skip
_MARKER = None
# The elements an insertion mode other than in body starts with.
_MODES = _TABLE_MODE | {"colgroup", "template"}
# A template's mode, as the first start tag in it sets it ("body" for any other).
_TEMPLATE_MODE = {
	"caption": "table", "colgroup": "table", "tbody": "table", "tfoot": "table",
	"thead": "table", "col": "colgroup", "tr": "tbody", "td": "tr", "th": "tr",
}  # fmt: skip
_IN_HEAD = frozenset((
	"base", "basefont", "bgsound", "link", "meta", "noframes", "script", "style",
	"template", "title",
))  # fmt: skip
_TABLE_CTX_STOP = frozenset(("table", "template", "#root"))
_TBODY_CTX = frozenset((*_TBODY, "template", "#root"))
_ROW_CTX = frozenset(("tr", "template", "#root"))


def _detach(n: Node) -> None:
	if n.parent is not None:
		n.parent.children.remove(n)
		n.parent = None


def _append(parent: Node, n: Node) -> None:
	_detach(n)
	n.parent = parent
	parent.children.append(n)


class _Builder:
	"""
	x/net/html's parser, as far as the writer depends on it: the in-body,
	table and template insertion modes, and its customizable <select>.
	"""

	def __init__(self) -> None:
		self.root = Node("el", "#root")
		self.stack = [self.root]  # the open elements
		# The active formatting elements; None is a marker.
		self.active: list[Node | None] = []
		self.form: Node | None = None

	@property
	def cur(self) -> Node:
		return self.stack[-1]

	def plain(self) -> bool:
		return _foreign(self.stack[-1])

	def feed(self, t: Tok, src: str) -> None:
		if t.kind == TEXT:
			s = newlines(src[t.start : t.end])
			self.text(unescape(s) if not t.name or t.name in _RCDATA else s)
		elif t.kind == START:
			self.start(t.name, t.attrs, t.self_closing)
		elif t.kind == END:
			self.end(t.name)
		elif t.kind == COMMENT:
			self._insert(Node("comment"))

	def _scope(self, tags: Collection[str], stop: frozenset[str] = _SCOPE) -> int:
		"""The index of the topmost element in tags that is in scope, or -1."""
		for i in range(len(self.stack) - 1, -1, -1):
			t = self.stack[i].tag
			if t in tags:
				return i
			if t in stop:
				return -1
		return -1

	def _pop_until(self, tags: Collection[str], stop: frozenset[str] = _SCOPE) -> bool:
		i = self._scope(tags, stop)
		if i > 0:
			del self.stack[i:]
		return i > 0

	def _clear(self, ctx: frozenset[str]) -> None:
		"""Back to a table, table body or row context."""
		while self.cur.tag not in ctx:
			self.stack.pop()

	def _mode(self) -> str:
		"""
		The insertion mode, by the element that sets it: a table element, or
		"template" until the template's content has one; "" for in body.
		"""
		for n in reversed(self.stack):
			if n.tag == "template":
				return {"": "template", "body": ""}.get(n.data, n.data)
			if n.tag in _MODES:
				return n.tag
		return ""

	def _foster(self, node: Node) -> None:
		"""Insert node before the open table, or into a template opened after it."""
		ti = max((i for i, n in enumerate(self.stack) if n.tag == "table"), default=-1)
		tj = max((i for i, n in enumerate(self.stack) if n.tag == "template"), default=-1)
		if tj > ti:
			_append(self.stack[tj], node)
			return
		table = self.stack[ti] if ti >= 0 else None
		parent = table.parent if table else self.root
		assert parent is not None
		k = parent.children.index(table) if table else len(parent.children)
		if node.kind == "text" and k > 0 and parent.children[k - 1].kind == "text":
			parent.children[k - 1].data += node.data
			return
		node.parent = parent
		parent.children.insert(k, node)

	def _insert(self, node: Node, foster: bool = True) -> None:
		parent = self.cur
		if foster and parent.tag in _TABLE_CTX:
			misplaced_element = node.kind == "el" and node.tag not in _TABLE_OK
			misplaced_text = node.kind == "text" and bool(node.data.strip(_HSPACE))
			if misplaced_element or misplaced_text:
				self._foster(node)
				return
		if node.kind == "text" and parent.children and parent.children[-1].kind == "text":
			parent.children[-1].data += node.data
		else:
			node.parent = parent
			parent.children.append(node)

	def _add(
		self,
		tag: str,
		attrs: list[tuple[str, str]],
		push: bool = True,
		foster: bool = True,
	) -> Node:
		node = Node("el", tag, attrs)
		self._insert(node, foster)
		if push:
			self.stack.append(node)
			if len(self.stack) > MAX_OPEN:
				raise ParseError("html: open stack of elements exceeds 512 nodes")
		return node

	def _reconstruct(self) -> None:
		"""A formatting element closed only implicitly opens again for what follows."""
		active = self.active
		if not active or active[-1] is _MARKER or active[-1] in self.stack:
			return
		i = len(active) - 1
		while i > 0 and active[i - 1] is not _MARKER and active[i - 1] not in self.stack:
			i -= 1
		for k in range(i, len(active)):
			elem = active[k]
			assert elem is not None
			active[k] = self._add(elem.tag, elem.attrs)

	def _clear_to_marker(self) -> None:
		while self.active and self.active.pop() is not _MARKER:
			pass

	def _start_foreign(
		self, tag: str, attrs: list[tuple[str, str]], self_closing: bool
	) -> bool:
		cur = self.stack[-1]
		if not _foreign(cur) or _integration(cur, tag):
			return False
		breakout = tag in _BREAKOUT or (
			tag == "font" and any(k in {"color", "face", "size"} for k, _ in attrs)
		)
		if not breakout:
			svg = cur.tag == "svg" or cur.tag.startswith("#svg-")
			self._add(("#svg-" if svg else "#math-") + tag, attrs, not self_closing)
			return True
		while _foreign(self.cur) and not _integration(self.cur, tag):
			self.stack.pop()
		return False

	def _start_mode(self, tag: str) -> str:
		mode = self._mode()
		if mode == "template" and tag not in _IN_HEAD:
			# The first start tag in a template sets its mode, kept in its data.
			tmpl = next(n for n in reversed(self.stack) if n.tag == "template")
			tmpl.data = _TEMPLATE_MODE.get(tag, "body")
			mode = self._mode()
		return mode

	def _start_li(self, tag: str) -> None:
		same = ("li",) if tag == "li" else ("dd", "dt")
		stack = self.stack
		for i in range(len(stack) - 1, 0, -1):
			t = stack[i].tag
			if t in same:
				del stack[i:]
				break
			if t in _SPECIAL and t not in {"address", "div", "p"}:
				break

	def _start_option(self, tag: str) -> None:
		if self._scope(("select",)) > 0:
			self._implied_end("optgroup" if tag == "option" else "")
		elif tag != "hr" and self.cur.tag == "option":
			self.stack.pop()

	def _start_a(self) -> None:
		stack, active = self.stack, self.active
		for e in reversed(active):
			if e is _MARKER:
				break
			if e.tag == "a":
				self._adopt("a")
				if e in stack:
					stack.remove(e)
				if e in active:
					active.remove(e)
				break

	def _start_formatting(
		self, tag: str, attrs: list[tuple[str, str]]
	) -> list[tuple[str, str]]:
		if tag not in _FORMATTING:
			return attrs
		attrs = sorted(attrs)
		k = 0
		for e in reversed(self.active[:]):  # Noah's ark: three of a kind at most
			if e is _MARKER:
				break
			if e.tag == tag and e.attrs == attrs:
				k += 1
				if k >= 3:
					self.active.remove(e)
		return attrs

	def _start_append(self, tag: str, node: Node) -> None:
		if tag in _FORMATTING:
			self.active.append(node)
		elif tag in _MARKER_TAGS:
			self.active.append(_MARKER)
		elif tag == "form" and not self._in("template"):
			self.form = node

	def _start_specific(self, tag: str) -> bool:
		if tag in _HEADINGS:
			if self.cur.tag in _HEADINGS:
				self.stack.pop()
			return False
		if tag in {"li", "dd", "dt"}:
			self._start_li(tag)
			return False
		if tag == "button":
			self._pop_until(("button",))
			return False
		if tag == "select":
			return self._pop_until(("select",))
		if tag == "input":
			self._pop_until(("select",))
			return False
		return self._start_specific_other(tag)

	def _start_specific_other(self, tag: str) -> bool:
		if tag in {"option", "optgroup", "hr"}:
			self._start_option(tag)
		elif tag in {"rb", "rtc", "rp", "rt"}:
			if self._scope(("ruby",)) > 0:
				self._implied_end("rtc" if tag in {"rp", "rt"} else "")
		elif tag == "a":
			self._start_a()
		return False

	def _start_table(
		self, tag: str, attrs: list[tuple[str, str]], self_closing: bool
	) -> bool:
		mode = self._start_mode(tag)
		return bool(
			mode
			and mode != "template"
			and self._table_start(tag, attrs, self_closing, mode)
		)

	def _start_form_block(self, tag: str) -> bool:
		return tag == "form" and self.form is not None and not self._in("template")

	def _start_reconstruct(self, tag: str) -> None:
		if tag not in _NO_RECONSTRUCT:
			self._reconstruct()
		if tag == "nobr" and self._scope(("nobr",)) >= 0:
			self._adopt("nobr")
			self._reconstruct()

	def _start_node(
		self, tag: str, attrs: list[tuple[str, str]], self_closing: bool
	) -> None:
		attrs = self._start_formatting(tag, attrs)
		push = tag not in _VOID and not (self_closing and tag in {"svg", "math"})
		node = self._add(tag, attrs, push)
		self._start_append(tag, node)

	def start(self, tag: str, attrs: list[tuple[str, str]], self_closing: bool) -> None:
		if self._start_foreign(tag, attrs, self_closing):
			return
		if tag in {"html", "body", "head", "frame", "frameset"}:
			return
		if tag == "image":
			tag = "img"
		if self._start_table(tag, attrs, self_closing):
			return
		if tag in _TABLE_PART:  # in body (a caption's <th> too, as x/net/html), ignored
			return
		if self._start_form_block(tag):
			return
		if tag in _P_CLOSERS:
			self._pop_until(("p",), _BUTTON_SCOPE)
		if self._start_specific(tag):
			return
		self._start_reconstruct(tag)
		self._start_node(tag, attrs, self_closing)

	def _implied_end(self, keep: str) -> None:
		while self.cur.tag in _IMPLIED_END and self.cur.tag != keep:
			self.stack.pop()

	def _in(self, tag: str) -> bool:
		return any(n.tag == tag for n in self.stack)

	def _table_start_cell(
		self, tag: str, attrs: list[tuple[str, str]], self_closing: bool, mode: str
	) -> bool:
		# x/net/html's caption mode lets th through
		if tag not in _TABLE_PART or (mode == "caption" and tag == "th"):
			return False
		if self._pop_until(
			("caption",) if mode == "caption" else ("td", "th"), _TABLE_SCOPE
		):
			self._clear_to_marker()
			self.start(tag, attrs, self_closing)
		return True

	def _table_start_colgroup(
		self, tag: str, attrs: list[tuple[str, str]], self_closing: bool
	) -> bool:
		if tag == "col":
			self._add(tag, attrs, False)
			return True
		if tag == "template":
			return False
		if self.cur.tag == "colgroup":
			self.stack.pop()
			self.start(tag, attrs, self_closing)
		return True

	def _table_start_tr(
		self, tag: str, attrs: list[tuple[str, str]], self_closing: bool
	) -> bool:
		if tag in {"td", "th"}:
			self._clear(_ROW_CTX)
			self._add(tag, attrs)
			self.active.append(_MARKER)
			return True
		if tag in _TABLE_PART:
			if self._pop_until(("tr",), _TABLE_SCOPE):
				self.start(tag, attrs, self_closing)
			return True
		return False

	def _table_start_tbody(
		self, tag: str, attrs: list[tuple[str, str]], self_closing: bool
	) -> bool:
		if tag == "tr":
			self._clear(_TBODY_CTX)
			self._add(tag, attrs)
			return True
		if tag in {"td", "th"}:
			self._clear(_TBODY_CTX)
			self._add("tr", [])
			self.start(tag, attrs, self_closing)
			return True
		if tag in _TABLE_PART:
			if self._scope(_TBODY, _TABLE_SCOPE) > 0:
				self._clear(_TBODY_CTX)
				self.stack.pop()
				self.start(tag, attrs, self_closing)
			return True
		return False

	def _table_start_section(self, tag: str, attrs: list[tuple[str, str]]) -> None:
		self._clear(_TABLE_CTX_STOP)
		if tag == "caption":
			self.active.append(_MARKER)
		self._add(tag, attrs)

	def _table_start_implied(
		self, tag: str, attrs: list[tuple[str, str]], self_closing: bool
	) -> None:
		self._clear(_TABLE_CTX_STOP)
		self._add("colgroup" if tag == "col" else "tbody", [])
		self.start(tag, attrs, self_closing)

	def _table_start_misc(self, tag: str, attrs: list[tuple[str, str]]) -> bool:
		if tag == "input" and ascii_lower(dict(attrs).get("type", "")) == "hidden":
			self._add(tag, attrs, False, False)
			return True
		if tag == "form":
			if self.form is None and not self._in("template"):
				self.form = self._add(tag, attrs, False)
			return True
		return False

	def _table_start(
		self, tag: str, attrs: list[tuple[str, str]], self_closing: bool, mode: str
	) -> bool:
		"""In a table mode: whether the start tag was dealt with."""
		if mode in {"td", "th", "caption"}:
			return self._table_start_cell(tag, attrs, self_closing, mode)
		if mode == "colgroup":
			return self._table_start_colgroup(tag, attrs, self_closing)
		if mode == "tr":
			if self._table_start_tr(tag, attrs, self_closing):
				return True
		elif mode in _TBODY and self._table_start_tbody(tag, attrs, self_closing):
			return True
		if tag in {"caption", "colgroup", *_TBODY}:
			self._table_start_section(tag, attrs)
			return True
		if tag in {"col", "td", "th", "tr"}:
			self._table_start_implied(tag, attrs, self_closing)
			return True
		if tag == "table":
			if self._pop_until(("table",), _TABLE_SCOPE):
				self.start(tag, attrs, self_closing)
			return True
		return self._table_start_misc(tag, attrs)

	def _end_foreign(self, tag: str) -> bool:
		stack = self.stack
		if not _foreign(self.cur):
			return False
		if tag in {"br", "p"}:
			while _foreign(self.cur) and not _integration(self.cur, None):
				stack.pop()
			return False
		for i in range(len(stack) - 1, 0, -1):
			n = stack[i]
			if not _foreign(n):
				break
			if n.tag.rpartition("-")[2] == tag or n.tag == tag:
				del stack[i:]
				return True
		return False

	def _end_colgroup(self, tag: str) -> None:
		if tag != "col" and self.cur.tag == "colgroup":
			self.stack.pop()
			if tag != "colgroup":
				self.end(tag)

	def _end_p(self) -> None:
		if self._scope(("p",), _BUTTON_SCOPE) < 0:
			self.start("p", [], False)
		self._pop_until(("p",), _BUTTON_SCOPE)

	def _end_form(self) -> None:
		if self._in("template"):
			if self._scope(("form",)) > 0:
				self._implied_end("")
				self._pop_until(("form",))
		else:
			node, self.form = self.form, None
			i = self._scope(("form",))
			if node is not None and i > 0 and self.stack[i] is node:
				self._implied_end("")
				self.stack.remove(node)

	def _end_template(self) -> None:
		i = next(
			(
				i
				for i in range(len(self.stack) - 1, 0, -1)
				if self.stack[i].tag == "template"
			),
			0,
		)
		if i:
			del self.stack[i:]
			self._clear_to_marker()

	def _end_body(self, tag: str) -> None:
		if tag == "p":
			self._end_p()
		elif tag == "li":
			self._pop_until(("li",), _LIST_SCOPE)
		elif tag in _HEADINGS:
			self._pop_until(_HEADINGS)
		elif tag in _FORMATTING:
			self._adopt(tag)
		elif tag == "br":
			self.start("br", [], False)
		else:
			self._end_misc(tag)

	def _end_misc(self, tag: str) -> None:
		if tag in {"applet", "marquee", "object"}:
			if self._pop_until((tag,)):
				self._clear_to_marker()
		elif tag == "form":
			self._end_form()
		elif tag == "template":
			self._end_template()
		elif tag not in {"html", "body"}:
			self._end_other(tag)

	def end(self, tag: str) -> None:
		if self._end_foreign(tag):
			return
		mode = self._mode()
		if mode == "template" and tag != "template":
			return
		if mode == "colgroup" and tag != "template":
			self._end_colgroup(tag)
		elif tag in _TABLE_END and mode and mode != "template":
			self._table_end(tag, mode)
		elif tag in _CLOSE_BLOCK:
			self._pop_until((tag,))
		else:
			self._end_body(tag)

	def _end_other(self, tag: str) -> None:
		for i in range(len(self.stack) - 1, 0, -1):
			t = self.stack[i].tag
			if t == tag:
				del self.stack[i:]
				return
			if t in _SPECIAL:
				return

	def _table_end_cell(self, tag: str) -> None:
		if tag in {"td", "th"}:
			if self._pop_until((tag,), _TABLE_SCOPE):
				self._clear_to_marker()
		elif (
			tag not in {"caption", "col", "colgroup"}
			and self._scope((tag,), _TABLE_SCOPE) > 0
		):
			self._pop_until(("td", "th"), _TABLE_SCOPE)
			self._clear_to_marker()
			self.end(tag)

	def _table_end_tr(self, tag: str) -> None:
		if tag == "tr":
			self._pop_until(("tr",), _TABLE_SCOPE)
		elif (
			tag == "table" or (tag in _TBODY and self._scope((tag,), _TABLE_SCOPE) > 0)
		) and self._pop_until(("tr",), _TABLE_SCOPE):
			self.end(tag)

	def _table_end_body(self, tag: str) -> None:
		if tag in _TBODY:
			self._pop_until((tag,), _TABLE_SCOPE)
		elif tag == "table" and self._pop_until(_TBODY, _TABLE_SCOPE):
			self.end(tag)

	def _table_end_caption(self, tag: str) -> None:
		if tag == "caption":
			if self._pop_until(("caption",), _TABLE_SCOPE):
				self._clear_to_marker()
		elif tag == "table" and self._pop_until(("caption",), _TABLE_SCOPE):
			self._clear_to_marker()
			self.end(tag)

	def _table_end(self, tag: str, mode: str) -> None:
		"""A table end tag in the insertion mode of mode, a table element."""
		if mode in {"td", "th"}:
			self._table_end_cell(tag)
		elif mode == "tr":
			self._table_end_tr(tag)
		elif mode in _TBODY:
			self._table_end_body(tag)
		elif mode == "caption":
			self._table_end_caption(tag)
		elif tag == "table":
			self._pop_until(("table",), _TABLE_SCOPE)

	def _adopt_lookup(self, tag: str) -> Node | None:
		for e in reversed(self.active):
			if e is _MARKER:
				break
			if e.tag == tag:
				return e
		return None

	def _adopt_forget(self, node: Node, bookmark: int) -> int:
		active = self.active
		ni = active.index(node)
		active.remove(node)
		return bookmark - 1 if ni <= bookmark else bookmark

	def _adopt_clone(self, node: Node) -> Node:
		clone = Node("el", node.tag, node.attrs)
		active = self.active
		active[active.index(node)] = clone
		self.stack[self.stack.index(node)] = clone
		return clone

	def _adopt_climb(self, fe: Node, fb: Node, bookmark: int) -> tuple[Node, int]:
		stack, active = self.stack, self.active
		last = fb
		x = stack.index(fb)
		j = 0
		while True:
			j += 1
			x -= 1
			node = stack[x]
			if node is fe:
				break
			if j > 3 and node in active:
				bookmark = self._adopt_forget(node, bookmark)
				continue
			if node not in active:
				stack.remove(node)
				continue
			node = self._adopt_clone(node)
			if last is fb:
				bookmark = active.index(node) + 1
			_append(node, last)
			last = node
		return last, bookmark

	def _adopt_insert(self, fe: Node, fb: Node, bookmark: int) -> None:
		active, stack = self.active, self.stack
		clone = Node("el", fe.tag, fe.attrs)
		for k in fb.children:
			k.parent = clone
		clone.children, fb.children = fb.children, []
		_append(fb, clone)
		if fe in active and active.index(fe) < bookmark:
			bookmark -= 1
		active.remove(fe)
		active.insert(bookmark, clone)
		stack.remove(fe)
		stack.insert(stack.index(fb) + 1, clone)

	def _adopt_finish(self, fe: Node, fb: Node, fi: int) -> None:
		stack, active = self.stack, self.active
		common = stack[fi - 1]
		bookmark = active.index(fe)
		last, bookmark = self._adopt_climb(fe, fb, bookmark)
		_detach(last)
		if common.tag in _TABLE_CTX:
			self._foster(last)
		else:
			_append(common, last)
		self._adopt_insert(fe, fb, bookmark)

	def _adopt_once(self, tag: str) -> bool:
		fe = self._adopt_lookup(tag)
		if fe is None:
			self._end_other(tag)
			return True
		stack, active = self.stack, self.active
		if fe not in stack:
			active.remove(fe)
			return True
		if self._scope((tag,)) < 0:
			return True
		fi = stack.index(fe)
		fb = next((e for e in stack[fi:] if e.tag in _SPECIAL), None)
		if fb is None:
			del stack[fi:]
			active.remove(fe)
			return True
		self._adopt_finish(fe, fb, fi)
		return False

	def _adopt(self, tag: str) -> None:
		"""The adoption agency algorithm, for the end tag of formatting element tag."""
		cur = self.stack[-1]
		if cur.tag == tag and cur not in self.active:
			self.stack.pop()
			return
		for _ in range(8):
			if self._adopt_once(tag):
				return

	def _text_colgroup(self, data: str, cur: Node) -> tuple[str, Node] | None:
		rest = data.lstrip(_HSPACE)
		if rest != data:
			self._insert(Node("text", data=data[: len(data) - len(rest)]))
		if not rest or cur.tag != "colgroup":
			return None
		self.stack.pop()
		return rest, self.cur

	def _text_reconstruct(self, cur: Node, data: str) -> bool:
		return not (cur.tag in _TABLE_CTX and not data.strip(_HSPACE)) and (
			not _foreign(cur) or _integration(cur, None)
		)

	def text(self, data: str) -> None:
		cur = self.cur
		if (
			cur.tag in {"pre", "listing", "textarea"}
			and not cur.children
			and data[:1] == "\n"
		):
			data = data[1:]  # a newline that starts a pre, listing or textarea
		if self._mode() == "colgroup":
			r = self._text_colgroup(data, cur)
			if r is None:
				return
			data, cur = r
		if not data:
			return
		if self._text_reconstruct(cur, data):
			self._reconstruct()
		self._insert(Node("text", data=data))


def parse_fragment(src: str) -> list[Node]:
	b = _Builder()
	for t in tokens(src, b.plain):
		b.feed(t, src)
	return b.root.children


# ---------------------------------------------------------------------------
# `clean` mode (R6.6-R6.7)

_DROPPED = frozenset((
	"script", "style", "template", "iframe", "noscript", "noembed", "noframes", "input",
	"select", "textarea", "button", "embed", "head", "meta", "link", "title", "base",
	"frame", "frameset", "canvas", "map",
))  # fmt: skip
_UNWRAP = frozenset((
	"p", "div", "section", "article", "main", "header", "footer", "aside", "nav",
	"figure", "figcaption", "address", "center", "hgroup", "fieldset", "legend", "dl",
	"dt", "dd", "form", "body", "html", "caption", "li", "tr", "td", "th", "thead",
	"tbody", "tfoot", "summary", "menu", "dir", "listing", "xmp", "plaintext", "search",
	"dialog", "option", "optgroup",
))  # fmt: skip
_BLOCK = _UNWRAP | frozenset((
	"h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "blockquote", "pre", "hr", "table",
	"details",
))  # fmt: skip
# Elements the inline writer gives markup of its own; a link, with a destination.
_MARKUP = frozenset((
	"em", "i", "strong", "b", "sup", "sub", "u", "small", "del", "s", "strike", "ins",
	"code", "kbd", "samp", "tt", "img", "audio", "video", "source", "object",
))  # fmt: skip
MAX_NEST = 16

# The dictionary's display table (R6.6): class -> DISPLAY_*, | GAP when the
# stylesheet sets the class apart, as wudict's htmlref.ParseCSS derives it.
DISPLAY_UNSET, DISPLAY_NONE, DISPLAY_INLINE, DISPLAY_BLOCK = 0, 1, 2, 3
_DISPLAY_MASK, GAP = 0x0F, 0x80

K_PARA, K_LIST, K_OTHER = 0, 1, 2
IN_PARA, IN_HEADING, IN_CELL = 0, 1, 2

_MD_ESC = {ord(c): "\\" + c for c in "\\`*_[]<>&~|"}
_HEADING_ESC = {ord(c): "\\" + c for c in "\\`*_[]<>&~"}
_TEXT_RUN = re.compile("([ \t\n\r\f]+)|[^ \t\n\r\f]+")
_ORDERED = re.compile("([0-9]+)[.)](?=[ \t\n]|\\Z)")  # an ordered list marker
_STAR = re.compile(r"(?<!\\)(?:\\\\)*\*")  # an unescaped `*`
_BACKTICKS = re.compile("`+")
_LIST_MARK = re.compile("[0-9]*(.)", re.DOTALL)
_ALTERNATE = {"-": "*", "*": "-", ".": ")", ")": "."}
_ALIGN = {"": "---", "left": ":--", "center": ":-:", "right": "--:"}


class Block:
	__slots__ = ("interrupts", "kind", "list", "md")

	def __init__(
		self, md: str, kind: int, lst: str = "", interrupts: bool = False
	) -> None:
		self.md, self.kind, self.list, self.interrupts = md, kind, lst, interrupts


def media_src(n: Node) -> str:
	def src(n: Node) -> str:
		return go_trim_space(n.attr("src") or "")

	if n.tag in {"audio", "video", "source"}:
		return src(n) or next(
			(
				s
				for k in n.children
				if k.kind == "el" and k.tag == "source" and (s := src(k))
			),
			"",
		)
	if n.tag == "object" and go_trim_space(n.attr("type") or "").lower().startswith(
		("audio/", "video/")
	):
		return go_trim_space(n.attr("data") or "")
	return ""


def dropped(n: Node) -> bool:
	if n.kind != "el":
		return n.kind == "comment"
	return _foreign(n) or n.tag in _DROPPED or (n.tag == "object" and not media_src(n))


def block_elem(n: Node) -> bool:
	return n.kind == "el" and n.tag in _BLOCK


def display(st: dict[str, int] | None, n: Node) -> int:
	"""The strongest display of n's classes."""
	if not st or n.kind != "el":
		return DISPLAY_UNSET
	return max(
		(st.get(c, 0) & _DISPLAY_MASK for c in _HFIELD.findall(n.attr("class") or "")),
		default=0,
	)


def gap(st: dict[str, int] | None, n: Node) -> bool:
	"""Whether the stylesheet sets n apart from its neighbours: a space each side."""
	if not st or n.kind != "el":
		return False
	return any(st.get(c, 0) & GAP for c in _HFIELD.findall(n.attr("class") or ""))


def skipped(st: dict[str, int] | None, n: Node) -> bool:
	return dropped(n) or display(st, n) == DISPLAY_NONE


def styled_block(st: dict[str, int] | None, n: Node) -> bool:
	return not block_elem(n) and display(st, n) == DISPLAY_BLOCK


def formatting(n: Node) -> bool:
	return bool(link_href(n)) if n.tag == "a" else n.tag in _MARKUP


def text_content(n: Node) -> str:
	out: list[str] = []

	def walk(n: Node) -> None:
		if n.kind == "text":
			out.append(n.data)
		elif n.tag == "br":
			out.append("\n")
		elif not dropped(n):
			for k in n.children:
				walk(k)

	walk(n)
	return "".join(out)


def list_mark(md: str) -> str:
	"""The marker character of a list's first item: `-`, `*`, `.` or `)`."""
	m = _LIST_MARK.match(md)
	return m[1] if m else ""


def alternate(md: str) -> str:
	"""md, a list, with the other marker (R6.10)."""
	frm = list_mark(md)
	lines = md.split("\n")
	for i, line in enumerate(lines):
		if line and line[0] != " ":
			j = len(line) - len(line.lstrip(string.digits))
			if line[j : j + 1] == frm:
				lines[i] = line[:j] + _ALTERNATE.get(frm, "") + line[j + 1 :]
	return "\n".join(lines)


def code_block(pre: Node) -> str:
	text = text_content(pre).removesuffix("\n")
	info = ""
	for k in pre.children:
		if k.kind == "el" and k.tag == "code":
			for cl in go_fields(k.attr("class") or ""):
				if (
					cl.startswith("language-")
					and len(cl) > 9
					and not any(c in cl[9:] for c in "`~")
				):
					info = cl[9:]
	fence = "`" * max(3, max(map(len, _BACKTICKS.findall(text)), default=0) + 1)
	return "\n".join([fence + info, *([text] if text else []), fence])


def cell_align(c: Node) -> str:
	for k, raw in c.attrs:
		v = go_trim_space(raw).lower()
		if k == "align":
			if v in {"left", "center", "right"}:
				return v
		elif k == "style":
			for decl in v.split(";"):
				key, sep, val = decl.partition(":")
				if sep and go_trim_space(key) == "text-align":
					val = go_trim_space(val)
					if val in {"left", "center", "right"}:
						return val
	return ""


def _table_rows(t: Node, st: dict[str, int] | None) -> list[list[Node]]:
	rows: list[list[Node]] = []

	def walk(n: Node) -> None:
		for k in n.children:
			if k.kind != "el" or skipped(st, k):
				continue
			if k.tag == "tr":
				rows.append(
					[c for c in k.children if c.kind == "el" and c.tag in {"td", "th"}]
				)
			elif k.tag in {"thead", "tbody", "tfoot"}:
				walk(k)

	walk(t)
	return rows


def _table_line(r: list[Node], cols: int, st: dict[str, int] | None) -> str:
	out = "|"
	for i in range(cols):
		md = ""
		if i < len(r) and not skipped(st, r[i]):
			w = Inline(IN_CELL, st)
			w.nodes(r[i].children)
			md = w.done()
		out += " " + md + " |" if md else " |"
	return out


def table(t: Node, st: dict[str, int] | None) -> str:
	rows = _table_rows(t, st)
	cols = max(map(len, rows), default=0)
	if cols == 0:
		return ""
	head = rows[0]
	delim = "".join(
		" " + _ALIGN[cell_align(head[i]) if i < len(head) else ""] + " |"
		for i in range(cols)
	)
	return "\n".join(
		[
			_table_line(head, cols, st),
			"|" + delim,
			*(_table_line(r, cols, st) for r in rows[1:]),
		]
	)


class Converter:
	def __init__(self, st: dict[str, int] | None) -> None:
		self.st = st
		self.holds: dict[int, bool] = {}

	def holds_block(self, n: Node) -> bool:
		"""
		Whether a block, by tag or stylesheet, is among n's descendants, outside
		anything skipped.
		"""
		v = self.holds.get(id(n))
		if v is None:
			st = self.st
			v = any(
				k.kind == "el"
				and not skipped(st, k)
				and (block_elem(k) or styled_block(st, k) or self.holds_block(k))
				for k in n.children
			)
			self.holds[id(n)] = v
		return v

	def _flow_add(self, out: list[Block], b: Block) -> None:
		if b.kind == K_LIST and out:
			p = out[-1]
			if (
				p.kind == K_LIST
				and p.list == b.list
				and list_mark(p.md) == list_mark(b.md)
			):
				b.md = alternate(b.md)
		out.append(b)

	def _flow_add_all(self, out: list[Block], blocks: list[Block]) -> None:
		for b in blocks:
			self._flow_add(out, b)

	def _flow_flush(self, para: Inline, out: list[Block]) -> Inline:
		if md := para.done():
			out.append(Block(md, K_PARA))
		return Inline(IN_PARA, self.st)

	def _flow_styled(self, n: Node, depth: int, para: Inline, out: list[Block]) -> Inline:
		para = self._flow_flush(para, out)
		if formatting(n):
			para.node(n)
			return self._flow_flush(para, out)
		self._flow_add_all(out, self.flow(n.children, depth))
		return para

	def _flow_node(self, n: Node, depth: int, para: Inline, out: list[Block]) -> Inline:
		st = self.st
		if skipped(st, n):
			return para
		if styled_block(st, n):
			return self._flow_styled(n, depth, para, out)
		if not block_elem(n):
			if n.kind == "el" and not formatting(n) and self.holds_block(n):
				# block-in-inline: its content joins this flow
				return self._flow_walk(n.children, depth, para, out)
			para.node(n)
			return para
		if n.tag in _UNWRAP or (
			n.tag in {"ul", "ol", "blockquote"} and depth >= MAX_NEST
		):
			para = self._flow_flush(para, out)
			self._flow_add_all(out, self.flow(n.children, depth))
			return para
		para = self._flow_flush(para, out)
		if b := self.block_of(n, depth):
			self._flow_add(out, b)
		return para

	def _flow_walk(
		self, nodes: list[Node], depth: int, para: Inline, out: list[Block]
	) -> Inline:
		for n in nodes:
			para = self._flow_node(n, depth, para, out)
		return para

	def flow(self, nodes: list[Node], depth: int) -> list[Block]:
		out: list[Block] = []
		para = Inline(IN_PARA, self.st)
		para = self._flow_walk(nodes, depth, para, out)
		if md := para.done():
			out.append(Block(md, K_PARA))
		return out

	def _block_heading(self, n: Node) -> Block | None:
		w = Inline(IN_HEADING, self.st)
		w.nodes(n.children)
		t = w.done()
		return (
			Block("#" * max(int(n.tag[1]), 3) + " " + esc_closing(t), K_OTHER)
			if t
			else None
		)

	def _block_quote(self, n: Node, depth: int) -> Block | None:
		inner = "\n\n".join(b.md for b in self.flow(n.children, depth + 1))
		lines = (">" + (" " + line if line else "") for line in inner.split("\n"))
		return Block("\n".join(lines), K_OTHER) if inner else None

	def block_of(self, n: Node, depth: int) -> Block | None:
		tag = n.tag
		if tag in _HEADINGS:
			return self._block_heading(n)
		if tag == "hr":
			return Block("***", K_OTHER)
		if tag == "pre":
			return Block(code_block(n), K_OTHER)
		if tag == "blockquote":
			return self._block_quote(n, depth)
		if tag in {"ul", "ol"}:
			md, interrupts = self.list_block(n, depth + 1)
			return Block(md, K_LIST, tag, interrupts) if md else None
		if tag == "table":
			md = table(n, self.st)
			return Block(md, K_OTHER) if md else None
		if tag == "details":
			return Block(self.details(n, depth), K_OTHER)
		return None

	def _list_groups(self, n: Node) -> list[list[Node]]:
		groups: list[list[Node]] = []
		for k in n.children:
			if skipped(self.st, k) or (k.kind == "text" and not go_trim_space(k.data)):
				continue
			if k.kind == "el" and k.tag == "li":
				groups.append(list(k.children))
			elif groups:
				groups[-1].append(k)
			else:
				groups.append([k])
		return groups

	def _list_tight(self, items: list[list[Block]]) -> bool:
		return all(
			b.kind == K_LIST and it[0].kind == K_PARA and b.interrupts
			for it in items
			for b in it[1:]
		)

	def _list_start(self, n: Node) -> int:
		if n.tag != "ol":
			return 1
		v = go_trim_space(n.attr("start") or "")
		if re.fullmatch("[+-]?[0-9]+", v) and 0 <= int(v) <= 999999999:
			return int(v)
		return 1

	def _list_item(self, marker: str, it: list[Block], sep: str) -> str:
		pad = " " * (len(marker) + 1)
		first, *rest = sep.join(b.md for b in it).split("\n")
		return "\n".join([marker + " " + first, *(pad + ln if ln else ln for ln in rest)])

	def list_block(self, n: Node, depth: int) -> tuple[str, bool]:
		groups = self._list_groups(n)
		items = [bs for bs in (self.flow(g, depth) for g in groups) if bs]
		if not items:
			return "", False
		tight = self._list_tight(items)
		start = self._list_start(n)
		sep = "\n" if tight else "\n\n"
		out = []
		for i, it in enumerate(items):
			marker = f"{start + i}." if n.tag == "ol" else "-"
			out.append(self._list_item(marker, it, sep))
		return sep.join(out), n.tag == "ul" or start == 1

	def details(self, n: Node, depth: int) -> str:
		summary, rest = "", []
		for k in n.children:
			if k.kind == "el" and k.tag == "summary" and not summary:
				summary = " ".join(go_fields(text_content(k)))
			else:
				rest.append(k)
		out = "<details>\n"
		if summary:
			out += "<summary>" + go_html_escape(summary) + "</summary>\n"
		if inner := "\n\n".join(b.md for b in self.flow(rest, depth)):
			out += "\n" + inner + "\n\n"
		return out + "</details>"


def esc_closing(t: str) -> str:
	"""Escape the first `#` of a trailing `#` run after a space (or alone)."""
	j = len(t.rstrip("#"))
	return t[:j] + "\\" + t[j:] if j < len(t) and (j == 0 or t[j - 1] == " ") else t


def line_start_escape(s: str, off: int) -> int:
	"""Where a line starting at off needs a backslash (R6.7), or -1."""
	if off >= len(s):
		return -1
	if s[off] in "#+-=:":
		return off
	m = _ORDERED.match(s, off)
	return m.end(1) if m and len(m[1]) <= 9 else -1


def marked(c: str) -> bool:
	"""A letter, mark or decimal digit."""
	cat = unicodedata.category(c)
	return cat[0] in "LM" or cat == "Nd"


class Inline:
	"""The inline content of a paragraph, heading or table cell."""

	def __init__(self, mode: int, st: dict[str, int] | None) -> None:
		self.st = st
		self.mode = mode
		self.b: list[str] = []
		self.n = 0  # length of the text in b
		self.line_start = True
		self.starts: list[int] = []  # offsets of line starts
		self.space = False
		self.brk = False
		self.lead = False  # a space before the first content: the parent writes it

	def _write(self, s: str) -> None:
		self.b.append(s)
		self.n += len(s)

	def value(self) -> str:
		s = "".join(self.b)
		self.b = [s]
		return s

	def last(self) -> str:
		for part in reversed(self.b):
			if part:
				return part[-1]
		return ""

	def done(self) -> str:
		s = self.value()
		for off in reversed(self.starts):
			at = line_start_escape(s, off)
			if at >= 0:
				s = s[:at] + "\\" + s[at:]
		return s

	def spaced(self) -> None:
		self.space = True
		if self.n == 0:
			self.lead = True

	def hoist(self, sub: Inline, before: bool) -> None:
		"""The space at an edge of an element's content goes outside its markup."""
		if sub.lead if before else sub.space:
			self.spaced()

	def pending(self) -> None:
		if self.n and self.brk:
			if self.mode == IN_PARA:
				self._write("<br>\n" if self.last() == "\\" else "\\\n")
				self.line_start = True
			else:
				self._write("<br>" if self.mode == IN_CELL else " ")
		elif self.n and self.space:
			self._write(" ")
		self.space = self.brk = False

	def syntax(self, s: str) -> None:
		self.pending()
		self._write(s)
		self.line_start = False

	def text(self, s: str) -> None:
		for m in _TEXT_RUN.finditer(s):
			if m[1]:
				self.spaced()
				continue
			self.pending()
			if self.line_start and self.mode == IN_PARA:
				self.starts.append(self.n)
			self._write(m[0].translate(_MD_ESC))
			self.line_start = False

	def nodes(self, ns: list[Node]) -> None:
		for n in ns:
			self.node(n)

	def sub(self, ns: list[Node]) -> Inline:
		s = Inline(self.mode, self.st)
		s.line_start = False
		s.nodes(ns)
		return s

	def node(self, n: Node) -> None:
		if n.kind == "text":
			self.text(n.data)
		elif n.kind == "el" and not skipped(self.st, n):
			if styled_block(self.st, n):
				if self.n:
					self.brk = True
				self._element(n)
				self.brk = True
			elif gap(self.st, n):
				self.spaced()
				self._element(n)
				self.space = True
			else:
				self._element(n)

	def _element_emphasis(self, n: Node) -> None:
		d, name = ("**", "strong") if n.tag in {"strong", "b"} else ("*", "em")
		sub = self.sub(n.children)
		inner = sub.done()
		self.hoist(sub, True)
		if inner:
			self.pending()
			if (
				marked(inner[0])
				and marked(inner[-1])
				and self.last() != "*"
				and not _STAR.search(inner)
			):
				self.syntax(d + inner + d)
			else:
				self.syntax(f"<{name}>{inner}</{name}>")
		self.hoist(sub, False)

	def _element_inline(self, n: Node) -> None:
		name = "del" if n.tag in {"s", "strike"} else n.tag
		sub = self.sub(n.children)
		self.hoist(sub, True)
		if inner := sub.done():
			self.syntax(f"<{name}>{inner}</{name}>")
		self.hoist(sub, False)

	def _element_code(self, n: Node) -> None:
		t = squash(text_content(n))
		if not t:
			return
		self.pending()
		if self.last() == "`":
			self.syntax("<code>")
			self.text(t)
			self.syntax("</code>")
			return
		if self.mode == IN_CELL:
			t = t.replace("|", "\\|")
		runs = set(map(len, _BACKTICKS.findall(t)))
		f = "`" * next(k for k in range(1, len(runs) + 2) if k not in runs)
		if t[0] == "`" or t[-1] == "`":
			t = " " + t + " "
		self.syntax(f + t + f)

	def _element_link(self, n: Node) -> None:
		href = link_href(n)
		if not href:
			self.nodes(n.children)
			return
		sub = self.sub(n.children)
		text = sub.done()
		self.hoist(sub, True)
		self.bang_guard()
		self.syntax("[" + text + "](" + self.cell_safe(dest(href), title(n)) + ")")
		self.hoist(sub, False)

	def _element_img(self, n: Node) -> None:
		src = link_target(n.attr("src") or "")
		alt = (
			squash(n.attr("alt") or "")
			.replace("\\", "\\\\")
			.replace("[", "\\[")
			.replace("]", "\\]")
		)
		if self.mode == IN_CELL:
			alt = alt.replace("|", "\\|")
		if src:
			self.bang_guard()
			self.syntax("![" + alt + "](" + self.cell_safe(dest(src), title(n)) + ")")
		elif alt:
			self.text(alt)

	def _element_media(self, n: Node) -> None:
		if s := media_src(n):
			self.bang_guard()
			self.syntax("[▶](" + self.cell_safe(dest(link_target(s)), "") + ")")

	def _element_other(self, n: Node) -> None:
		block = block_elem(n)
		if block and self.n:
			self.brk = True
		self.nodes(n.children)
		if block:
			self.brk = True

	def _element(self, n: Node) -> None:
		tag = n.tag
		if tag == "br":
			if self.n:
				self.brk = True
		elif tag in {"em", "i", "strong", "b"}:
			self._element_emphasis(n)
		elif tag in {"sup", "sub", "u", "small", "del", "s", "strike", "ins", "kbd"}:
			self._element_inline(n)
		elif tag in {"code", "samp", "tt"}:
			self._element_code(n)
		elif tag == "a":
			self._element_link(n)
		elif tag == "img":
			self._element_img(n)
		elif tag in {"audio", "video", "source", "object"}:
			self._element_media(n)
		else:
			self._element_other(n)

	def bang_guard(self) -> None:
		"""Escape a `!` the next `[` would turn into an image."""
		if self.space or self.brk or not self.n:
			return
		s = self.value()
		if s[-1] == "!" and s[-2:-1] != "\\":
			self.b = [s[:-1] + "\\!"]
			self.n += 1

	def cell_safe(self, d: str, t: str) -> str:
		if self.mode != IN_CELL:
			return d + t
		return d.replace("|", "%7C") + t.replace("|", "\\|")


def title(n: Node) -> str:
	t = squash(n.attr("title") or "")
	return ' "' + t.replace("\\", "\\\\").replace('"', '\\"') + '"' if t else ""


def clean_body(src: str, st: dict[str, int] | None = None) -> str:
	"""
	`clean` mode (R6.6-R6.7); raises CleanError. st is the dictionary's
	display table ({class: DISPLAY_* | GAP}), None without a stylesheet.
	"""
	try:
		nodes = parse_fragment(valid_text(src))
	except ParseError as e:
		raise CleanError("the article", str(e)) from e
	# The converter recurses per level of a tree MAX_OPEN deep at most.
	limit = sys.getrecursionlimit()
	sys.setrecursionlimit(max(limit, 12 * MAX_OPEN))
	try:
		md = "\n\n".join(b.md for b in Converter(st).flow(nodes, 0))
	finally:
		sys.setrecursionlimit(limit)
	if md.startswith("see:") and "\n" not in md:
		md = "see\\:" + md[4:]
	if md and any(
		t.level == 0 and t.type == "heading_open" and t.tag in {"h1", "h2"}
		for t in block_parse(md)
	):
		raise CleanError("a heading", "it would read as the start of an entry")
	return md


# ---------------------------------------------------------------------------
# `html` mode (R6.5)

# A type-6 start tag the reader (goldmark) opens a block with.
_TYPE6_START = re.compile("<([A-Za-z][A-Za-z0-9]*)(?: |>|/>)")
_TYPE6 = frozenset((
	"address", "article", "aside", "base", "basefont", "blockquote", "body", "caption",
	"center", "col", "colgroup", "dd", "details", "dialog", "dir", "div", "dl", "dt",
	"fieldset", "figcaption", "figure", "footer", "form", "frame", "frameset", "h1",
	"h2", "h3", "h4", "h5", "h6", "head", "header", "hr", "html", "iframe", "legend",
	"li", "link", "main", "menu", "menuitem", "nav", "noframes", "ol", "optgroup",
	"option", "p", "param", "search", "section", "summary", "table", "tbody", "td",
	"tfoot", "th", "thead", "title", "tr", "track", "ul",
))  # fmt: skip
_BLANK_LINE = re.compile("^[ \t]*$", re.MULTILINE)


def _wrapped_kids(s: str, b: _Builder, kids: list[Node], tag: str) -> bool:
	try:
		for t in tokens(s, b.plain):
			b.feed(t, s)
			if (
				len(kids) > 1
				and sum(k.kind != "text" or bool(k.data.strip(" \t\n\f")) for k in kids)
				> 1
			):
				return False  # nothing is ever taken away
	except ParseError:
		return False
	only = [k for k in kids if k.kind != "text" or k.data.strip(" \t\n\f")]
	return len(only) == 1 and only[0].kind == "el" and only[0].tag == tag


def _wrapped(s: str) -> bool:
	"""Whether s is one element that starts a type-6 HTML block, and nothing else."""
	m = _TYPE6_START.match(s)
	if not m or (tag := m[1].lower()) not in _TYPE6:
		return False
	b = _Builder()
	return _wrapped_kids(s, b, b.root.children, tag)


def _pre_texts(s: str) -> list[tuple[int, int]]:
	"""Where the text of each pre, textarea or listing element lies."""
	keep, depth = [], 0
	for t in tokens(s):
		if (t.kind == END or (t.kind == START and not t.self_closing)) and t.name in {
			"pre",
			"textarea",
			"listing",
		}:
			depth = depth + 1 if t.kind == START else max(depth - 1, 0)
		elif t.kind == TEXT and depth:
			keep.append((t.start, t.end))
	return keep


def _no_blank_lines(s: str) -> str:
	"""
	Remove blank lines from s; one inside pre, textarea or listing text becomes
	`&#10;` at the start of the next line.
	"""
	if not _BLANK_LINE.search(s):
		return s
	keep = _pre_texts(s)
	out, at = [], 0
	for line in s.split("\n"):
		if line.strip(" \t"):
			out.append(line + "\n")
		elif any(a <= at < b for a, b in keep):
			out.append(line + "&#10;")
		at += len(line) + 1
	return "".join(out).rstrip("\n")


def _canon_raw_start(t: Tok, raw: str) -> bool:
	return (
		not raw and t.name in _RAW_TEXT and t.name != "plaintext" and not t.self_closing
	)


def _canon_start(t: Tok) -> str | None:
	attrs = [(k, _canon_attr(k, v)) for k, v in t.attrs]
	if attrs == t.attrs:
		return None
	tag = t.name + "".join(f' {k}="{v.translate(_XNET_ESC)}"' for k, v in attrs)
	return "<" + tag + ("/>" if t.self_closing else ">")


def _canon_token(doc: str, t: Tok, raw: str) -> tuple[str, str]:
	chunk = doc[t.start : t.end]
	if t.kind == START:
		if _canon_raw_start(t, raw):
			raw = t.name
		chunk = _canon_start(t) or chunk
	elif t.kind == END and t.name == raw:
		raw = ""
	elif t.kind == TEXT and raw == "style":
		chunk = _rewrite_css(chunk)
	return chunk, raw


def canon_links(doc: str) -> str:
	"""htmlref.CanonLinks: every lookup link in its canonical spelling."""
	low = doc.lower()
	if "bword:" not in low and "entry://@" not in low:
		return doc
	out, raw = [], ""
	for t in tokens(doc):
		chunk, raw = _canon_token(doc, t, raw)
		out.append(chunk)
	return "".join(out)


_URL_ATTR = frozenset(
	("src", "href", "data", "poster", "background", "longdesc", "usemap")
)
_CSS_URL = re.compile(
	r"""url\([ \t\n\f\r]*(?:"([^"]*)"|'([^']*)'|([^) \t\n\f\r]*))[ \t\n\f\r]*\)""",
	re.IGNORECASE,
)


def _canon_attr(k: str, v: str) -> str:
	if k == "style":
		return _rewrite_css(v)
	if k in {"srcset", "imagesrcset"} or k.endswith(("-srcset", ":srcset")):
		return _rewrite_srcset(v)
	if k[max(k.rfind("-"), k.rfind(":")) + 1 :] in _URL_ATTR:  # src, data-src, xlink:href
		return canon_ref(clean_ref(v))
	return v


def _rewrite_css(css: str) -> str:
	if "url(" not in css and "URL(" not in css and "Url(" not in css:
		return css

	def one(m: re.Match[str]) -> str:
		ref = (m[1] or "") + (m[2] or "") + (m[3] or "")
		nu = canon_ref(clean_ref(ref))
		if nu == ref:
			return m[0]
		if any(c in nu for c in " \t()\"'"):
			return "url('" + nu.replace("'", "%27") + "')"
		return "url(" + nu + ")"

	return _CSS_URL.sub(one, css)


def _rewrite_srcset(val: str) -> str:
	parts = val.split(",")
	changed = False
	for i, p in enumerate(parts):
		fs = go_fields(p)
		if fs and (nu := canon_ref(clean_ref(fs[0]))) != fs[0]:
			fs[0] = nu
			parts[i] = " ".join(fs)
			changed = True
	return ", ".join(parts) if changed else val


def html_body(src: str) -> str:
	"""`html` mode (R6.5)."""
	s = canon_links(valid_text(src)).strip(" \t\r\n\f")
	if not s:
		return ""
	s = _no_blank_lines(newlines(s))
	return s if _wrapped(s) else "<div>\n" + s + "\n</div>"


# ---------------------------------------------------------------------------
# Names and header keys (R6.2-R6.3)

_NAME_MAP = dict.fromkeys((*range(32), 127)) | dict.fromkeys(map(ord, "\r\n\t"), " ")
_NOT_KEY = re.compile("[^a-z0-9]+")


def repair_name(s: str) -> str:
	"""R6.2 on a name or header value."""
	return _SURROGATES.sub("\ufffd", s).translate(_NAME_MAP).strip(" ")


def heading_esc(s: str) -> str:
	"""A name as the text of a heading (R6.2)."""
	return esc_closing(s.translate(_HEADING_ESC))


def field_key(name: str) -> str:
	"""R6.3: a source key as a header key, "" when nothing of it is usable."""
	k = _NOT_KEY.sub("-", go_lower(name)).strip("-")
	if k[:1].isdigit() or k in {"wudict", "from", "to", "meta"}:
		k = "x-" + k
	return k


# ---------------------------------------------------------------------------
# The reader (§3)

_TAG = re.compile("[A-Za-z][A-Za-z0-9-]*")
_HTML6 = _TYPE6 | {"meta"}  # goldmark's type-6 names
# What may follow a type-7 tag's name in goldmark: attributes, then spaces
# (not tabs), `>` or `/>`, and spaces to the end of the line.
_TYPE7_REST = re.compile(
	"((?:[ \t\r\n]+[A-Za-z_:][A-Za-z0-9:._-]*"
	"(?:[ \t\r\n]*=[ \t\r\n]*(?:\"[^\"]*\"|'[^']*'|[^\x00-\x20\"'=<>`]+))?)*) */?> *\\Z"
)
# What ends an HTML block of types 1-5 (CommonMark 4.6, not HTML: type 2 ends
# at `-->` only); 6 and 7 end before a blank line.
_HTML_END1 = (b"</script>", b"</pre>", b"</style>", b"</textarea>")
_HTML_END = {2: "-->", 3: "?>", 4: ">", 5: "]]>"}


def _html_ends(kind: int, line: str) -> bool:
	"""Whether line ends an HTML block of type 1-5, as goldmark decides it."""
	if kind == 1:  # bytes fold ASCII only, as goldmark: `</ſcript>` ends nothing
		b = line.encode("utf-8", "surrogatepass").lower()
		return any(t in b for t in _HTML_END1)
	return _HTML_END[kind] in line


def _html_block_type1(line: str) -> int:
	for name in ("textarea", "script", "style", "pre"):
		if line[1 : len(name) + 1].lower() == name:
			rest = line[len(name) + 1 :]
			if rest[:1] in {"", " ", "\t", "\r", ">"} or rest.startswith("/>"):
				return 1
			break
	return 0


def _html_block_marker(line: str) -> int:
	if line.startswith("<!--"):
		return 2
	if line[1] == "?":
		return 3
	if line[1] == "!" and "A" <= line[2:3] <= "Z":
		return 4
	if line.startswith("<![CDATA["):
		return 5
	return 0


def _html_block_tag(
	name: str, rest: str, closing: bool, in_paragraph: bool, eof: bool
) -> int:
	if t7 := _TYPE7_REST.match(rest):
		if name in _HTML6:
			return 6
		if (
			name not in {"script", "style", "pre"}
			and not in_paragraph
			and not (closing and t7[1])
		):
			return 7
	if name in _HTML6 and (
		rest[:1] in {" ", ">"} or rest.startswith("/>") or (not rest and eof)
	):
		return 6
	return 0


def html_block_start(line: str, in_paragraph: bool, eof: bool) -> int:
	"""
	The kind of HTML block line starts, 0 for none, as goldmark decides it:
	CommonMark 4.6 but for `<pre/>` (type 1), `</textarea>`, `</ span>` (type
	7), `meta` (a type-6 name), a tab after the tag or before `>` and a bare
	`<div` line but the last (none), `<!doctype` (none). in_paragraph: a
	paragraph is open; eof: the line ends the text without a newline.
	"""
	if len(line) < 2 or line[0] != "<":
		return 0
	if kind := _html_block_type1(line):
		return kind
	if kind := _html_block_marker(line):
		return kind
	closing = line[1] == "/"
	m = _TAG.match(line, len(line) - len(line[2:].lstrip(" ")) if closing else 1)
	if not m:
		return 0
	name, rest = m[0].lower(), line[m.end() :]
	return _html_block_tag(name, rest, closing, in_paragraph, eof)


_UNDERLINE = re.compile("(?:=+|-+)[ \t]*")
_PARSER: MarkdownIt | None = None


class _Rules:
	"""The parser rules markdown-it is given, with the originals they wrap."""

	def __init__(self, md: MarkdownIt) -> None:
		self.md = md
		rules = {r.name: r for r in md.block.ruler.__rules__}
		self.heading = rules["heading"].fn
		self.lheading = rules["lheading"].fn
		self.reference = rules["reference"].fn
		self.paragraph = rules["paragraph"].fn

	def atx(self, state: Any, start: int, end: int, silent: bool) -> Any:
		ok = self.heading(state, start, end, silent)
		if ok and not silent:
			at = state.bMarks[start] + state.tShift[start] + len(state.tokens[-1].markup)
			s = state.src[at : state.eMarks[start]].rstrip(" \t")
			t = s.rstrip("#")
			state.tokens[-2].content = (
				t if t != s and t.endswith((" ", "\t")) else s
			).strip(" \t")
		return ok

	def setext(self, state: Any, start: int, end: int, silent: bool) -> Any:
		ok = self.lheading(state, start, end, silent)
		if ok and not silent:
			text = state.getLines(start, state.line - 1, state.blkIndent, False)
			state.tokens[-2].content = text.strip(" \t")
		return ok

	def para(self, state: Any, start: int, end: int, silent: bool) -> Any:
		ok = self.paragraph(state, start, end, silent)
		if ok and not silent:
			# markdown-it strips any whitespace; refill only when an edge has some
			last = state.line - 1
			first = state.src[state.bMarks[start] + state.tShift[start]]
			tail = state.src[state.bMarks[last] : state.eMarks[last]].rstrip(" \t")
			if first.isspace() or tail[-1:].isspace():
				text = state.getLines(start, state.line, state.blkIndent, False)
				state.tokens[-2].content = text.strip(" \t")
		return ok

	def _html_block_end(
		self, state: Any, kind: int, line: str, start: int, end: int
	) -> int:
		ends, k = kind < 6, start + 1
		if ends and _html_ends(kind, line):
			return k
		while k < end and state.sCount[k] >= state.blkIndent:
			text = state.src[state.bMarks[k] + state.tShift[k] : state.eMarks[k]]
			if not ends and not text:
				break
			k += 1
			if ends and _html_ends(kind, text):
				break
		return k

	def html_block(self, state: Any, start: int, end: int, silent: bool) -> bool:
		# A rule is called silently to ask whether its block interrupts a paragraph.
		if state.is_code_block(start):
			return False
		line = state.src[state.bMarks[start] + state.tShift[start] : state.eMarks[start]]
		kind = html_block_start(line, silent, state.eMarks[start] >= len(state.src))
		if not kind or silent:
			return bool(kind)
		k = self._html_block_end(state, kind, line, start, end)
		state.line = k
		token = state.push("html_block", "", 0)
		token.map = [start, k]
		token.content = state.getLines(start, k, state.blkIndent, True)
		return True

	def ref(self, state: Any, start: int, end: int, silent: bool) -> bool:
		# A definition ends before a setext underline: `[a]:` over `===` is a heading.
		if not state.src.startswith("[", state.bMarks[start] + state.tShift[start]):
			return False
		k, top = start + 1, state.lineMax
		while k < top and not state.isEmpty(k):
			if state.sCount[k] - state.blkIndent < 4 and _UNDERLINE.fullmatch(
				state.src, state.bMarks[k] + state.tShift[k], state.eMarks[k]
			):
				break
			k += 1
		state.lineMax = k
		try:
			ok = self.reference(state, start, end, silent)
		finally:
			state.lineMax = top
		if ok and not silent:
			state.env["_wumd_ref"] = state.line
		return ok

	def continued(self, state: Any, start: int, end: int, silent: bool) -> bool:
		if silent or state.env.get("_wumd_ref") != start:
			return False
		if (
			0 <= state.sCount[start] - state.blkIndent <= 3
		):  # else a lazy continuation line
			parent, state.parentType = state.parentType, "paragraph"
			stop = any(
				r(state, start, end, True)
				for r in self.md.block.ruler.getRules("paragraph")
			)
			state.parentType = parent
			if stop:
				return False
		return (
			self.ref(state, start, end, False)
			or self.setext(state, start, end, False)
			or self.para(state, start, end, False)
		)


def parser() -> MarkdownIt:
	"""
	Stock CommonMark with tables, where markdown-it departs from CommonMark:
	headings and paragraphs are trimmed of spaces and tabs only (R3.4); HTML
	blocks start as CommonMark says; the lines after a link reference
	definition continue its paragraph; an autolink's text is its URL as
	written; a destination is neither refused nor reparsed, only
	percent-encoded (R4.1, R5.3); and blocks nest 100 deep, not 20.
	"""
	global _PARSER
	if _PARSER is not None:
		return _PARSER
	import mdurl
	from markdown_it import MarkdownIt

	# 20 levels would drop what the writer nests deeper (R6.10: 16 lists are
	# 32); markdown-it recurses per level, so a bound stays (R9.3).
	md = MarkdownIt("commonmark", {"html": True, "maxNesting": 100}).enable("table")
	setattr(md, "normalizeLinkText", str)  # noqa: B010
	# Its parse and format of a URL drop an empty user (`entry:@sub` would be
	# `entry:sub`) and punycode hosts; goldmark only percent-encodes.
	setattr(md, "normalizeLink", mdurl.encode)  # noqa: B010
	setattr(md, "validateLink", lambda _: True)  # noqa: B010  # no sanitizing
	rules = {r.name: r for r in md.block.ruler.__rules__}
	rule = _Rules(md)
	for k, fn in (
		("heading", rule.atx),
		("lheading", rule.setext),
		("html_block", rule.html_block),
		("reference", rule.ref),
		("paragraph", rule.para),
	):
		md.block.ruler.at(k, fn, {"alt": rules[k].alt})
	md.block.ruler.before("table", "wumd_continued", rule.continued)
	_PARSER = md
	return md


def block_parse(text: str, refs: dict[str, Any] | None = None) -> list[Token]:
	"""
	The block tokens of decoded text; inline tokens not parsed. refs, every
	link reference definition known, gains those of text.
	"""
	md = parser()
	out: list[Token] = []
	md.block.parse(text, md, {"references": {} if refs is None else refs}, out)
	return out


MAX_MARKDOWN = 1 << 30  # what a compressed file may unpack to (R2.4)
_INVALID_BYTE = re.compile("[\x00\udc80-\udcff]")  # one U+FFFD each, as Go decodes
# What a broken gzip stream raises; any other OSError is the file system's.
_GZIP_ERRORS = (gzip.BadGzipFile, EOFError, zlib.error)


def decode(b: bytes) -> str:
	"""R2.1."""
	s = newlines(b.removeprefix(b"\xef\xbb\xbf").decode("utf-8", "surrogateescape"))
	return _INVALID_BYTE.sub("\ufffd", s)


# Read file in chunks, decode once, one block at a
# time, into a temporary file, or into memory. The pass
# that reads it also finds where every candidate line starts (_CAND), as
# UTF-8 offsets, and use these markers to cut the chunks.

_READ_SIZE = 1 << 18  # chunk size; expose for tests to make it small
HEAD_MAX = 64 << 10  # max chunk size
_BOM = b"\xef\xbb\xbf"
_CAND = re.compile(rb"\n##(?=[ \t\n])")  # delimiter: a LF + line that may start an entry


class _Repair(Exception):  # noqa: N818
	"""A plain file R2.1 changes: it is decoded, not read in place."""


def _blocks(f: IO[bytes]) -> Iterator[bytes]:
	while b := f.read(_READ_SIZE):
		yield b


def _gzip_blocks(f: Any) -> Iterator[bytes]:
	"""The decompressed blocks of f, bounded by MAX_MARKDOWN (R2.4)."""
	n = 0
	while True:
		try:
			b = f.read(_READ_SIZE)
		except _GZIP_ERRORS as e:
			raise FormatError("E-format", f"not a gzip stream: {e}") from e
		if not b:
			return
		n += len(b)
		if n > MAX_MARKDOWN:
			raise FormatError(
				"E-format", f"decompressed markdown over {MAX_MARKDOWN} bytes"
			)
		yield b


def _decoded(blocks: Iterable[bytes]) -> Iterator[bytes]:
	"""
	decode, a block at a time, as UTF-8: a BOM, a UTF-8 sequence or a CR LF
	cut by a block boundary is carried to the next block.
	"""
	dec = codecs.getincrementaldecoder("utf-8-sig")("surrogateescape")
	cr = ""  # a CR ending the last block, which a LF may follow
	for b in blocks:
		s = cr + dec.decode(b)
		s, cr = (s[:-1], "\r") if s.endswith("\r") else (s, "")
		yield _INVALID_BYTE.sub("\ufffd", newlines(s)).encode()
	yield _INVALID_BYTE.sub("\ufffd", newlines(cr + dec.decode(b"", True))).encode()


def _in_place(blocks: Iterable[bytes]) -> Iterator[bytes]:
	"""
	The blocks as they are, raising _Repair at one R2.1 would change. A BOM
	is not looked for: _open does, at the start of the file.
	"""
	dec = codecs.getincrementaldecoder("utf-8")()
	for b in blocks:
		if b"\r" in b or b"\0" in b:
			raise _Repair
		try:
			dec.decode(b)
		except UnicodeDecodeError:
			raise _Repair from None
		yield b
	try:
		dec.decode(b"", True)
	except UnicodeDecodeError:
		raise _Repair from None


def _index(
	blocks: Iterable[bytes], out: IO[bytes] | None = None
) -> tuple[int, array[int]]:
	"""
	The size of the text in blocks and where each of its candidate lines
	starts, writing the text to out. The last three bytes of a block are
	searched again with the next: a match is four bytes, so one starting in
	them was not complete before.
	"""
	cands, tail, off, size = array("q"), b"\n", -1, 0  # the text starts a line
	for b in blocks:
		if out is not None:
			out.write(b)
		size += len(b)
		buf = tail + b
		cands.extend(m.start() + off + 1 for m in _CAND.finditer(buf))
		tail = buf[-3:]
		off += len(buf) - len(tail)
	if tail.endswith(b"\n##"):  # a last line that is exactly `##`
		cands.append(size - 2)
	return size, cands


def _spool(blocks: Iterable[bytes]) -> tuple[IO[bytes], int, array[int]]:
	"""_index, writing the text to a temporary file, or to memory without one."""
	try:
		f: IO[bytes] = tempfile.TemporaryFile()
	except OSError:
		f = io.BytesIO()
	try:
		return (f, *_index(blocks, f))
	except BaseException:
		f.close()
		raise


def _check_head(raw: bytes) -> None:
	"""
	check_header on the first HEAD_MAX bytes of a file, where they hold lines
	1-2 whole: a file that is no wudict markdown is refused before it is read.
	"""
	b = b"".join(_decoded((raw,)))[:HEAD_MAX]
	if b.count(b"\n") >= 2:
		check_header(b.decode("utf-8", "replace"))


def _open(path: str) -> tuple[IO[bytes], int, array[int]]:
	"""The decoded text of a file as a file, its size and its candidate lines."""
	if path.lower().endswith((".gz", ".dz")):
		with gzip.open(path, "rb") as z:
			_check_head(next(_gzip_blocks(z), b"")[:HEAD_MAX])
			z.seek(0)
			return _spool(_decoded(_gzip_blocks(z)))
	f = open(path, "rb")  # noqa: SIM115
	try:
		head = f.read(HEAD_MAX)
		_check_head(head)
		if not head.startswith(_BOM):
			f.seek(0)
			try:
				return (f, *_index(_in_place(_blocks(f))))
			except _Repair:
				pass
		f.seek(0)
		text = _spool(_decoded(_blocks(f)))
	except BaseException:
		f.close()
		raise
	f.close()
	return text


def head_lines(s: str, n: int) -> list[str]:
	"""The first n lines of s, "" past its end, without copying the rest of s."""
	end: int = -1
	for _ in range(n):
		end = s.find("\n", end + 1)
		if end < 0:
			end = len(s)
			break
	return [*s[:end].split("\n"), *[""] * n][:n]


def check_header(text: str) -> None:
	"""R3.1: the title line and the version line."""
	line1, line2 = head_lines(text, 2)
	if not (
		len(line1) > 2
		and line1[0] == "#"
		and line1[1] in " \t"
		and line1[1:].strip(" \t")
	):
		raise FormatError("E-format", "line 1 must be `# ` and the dictionary title")
	k = line2[:6]
	if not (
		k.isascii() and k.lower() == "wudict" and line2[6:].lstrip(" \t").startswith(":")
	):
		raise FormatError(
			"E-format", "line 2 must be `wudict: 1`, the version of the format"
		)
	kv = parse_field(line2)
	if not kv or kv[0] != "wudict":
		raise FormatError("E-version", "line 2 must be `wudict: 1`")
	v = kv[1]
	if not re.fullmatch("[0-9]+(?:\\.[0-9]+)?", v, re.ASCII):
		raise FormatError("E-version", f"line 2 must be `wudict: 1`, not {v!r}")
	if v.partition(".")[0].lstrip("0") != "1":
		raise FormatError(
			"E-version", f"version {v} is not supported; this reader reads `wudict: 1`"
		)


def parse_field(line: str) -> tuple[str, str] | None:
	"""`key: value` (R3.2)."""
	m = re.match("([a-z][a-z0-9-]*):[ \t](.*)", line, re.DOTALL)
	return (m[1], v) if m and (v := m[2].strip(" \t")) else None


def _token_map(t: Token) -> list[int]:
	assert t.map is not None
	return t.map


def top_blocks(tokens: list[Token], stop: int | None = None) -> list[tuple[int, int]]:
	"""
	The top-level blocks of a token stream, before token stop, as (first,
	last) index pairs.
	"""
	out, i, n = [], 0, len(tokens) if stop is None else stop
	while i < n:
		j = i + 1
		depth: int = tokens[i].nesting
		while depth > 0:
			depth += tokens[j].nesting
			j += 1
		out.append((i, j - 1))
		i = j
	return out


_CANDIDATE = re.compile("^##(?=[ \t]|$)", re.MULTILINE)  # a line that may start an entry


def _swallowed(line: str, start: int) -> str:
	return (
		f"{go_quote(clip(line))} is inside the HTML block that starts on line {start}, so"
		" it is not an entry; end that block before it (a blank line, or its closing tag)"
	)


def clip(s: str) -> str:
	"""A line quoted in a warning, cut at 60 bytes."""
	b = s.rstrip("\r").encode()
	return b[:60].decode(errors="ignore") + "\u2026" if len(b) > 60 else s.rstrip("\r")


def go_quote(s: str) -> str:
	"""strconv.Quote."""
	out = ['"']
	for c in s:
		if c in '"\\':
			out.append("\\" + c)
		elif c.isprintable():
			out.append(c)
		else:
			o = ord(c)
			esc = {7: "a", 8: "b", 9: "t", 10: "n", 11: "v", 12: "f", 13: "r"}.get(o)
			out.append(
				"\\" + esc
				if esc
				else f"\\x{o:02x}"
				if o < 0x80
				else f"\\u{o:04x}"
				if o < 0x10000
				else f"\\U{o:08x}"
			)
	return "".join(out) + '"'


def _is_h2(t: Token) -> bool:
	"""A heading that starts an entry (R3.5): `## `; a setext one is content."""
	return t.type == "heading_open" and t.markup == "##"


_INLINE_SYNTAX = re.compile(
	r"[\n!#$%&*+\-:<=>@\[\\\]^_`{}~]"
)  # markdown-it's terminators


def plain(children: list[Token]) -> str:
	"""R3.4: the text content of inline tokens."""
	out = []
	for c in children:
		if c.type in {"text", "text_special", "code_inline"}:
			out.append(c.content)
		elif c.type in {"softbreak", "hardbreak"}:
			out.append(" ")
		elif c.type == "image":
			out.append(plain(c.children or []))
	return "".join(out)


class Entry:
	__slots__ = ("chunk", "folded", "group", "line", "names", "see")

	def __init__(
		self, names: list[str], chunk: int, group: int, line: int, see: str
	) -> None:
		self.names, self.chunk, self.group, self.line, self.see = (
			names,
			chunk,
			group,
			line,
			see,
		)
		self.folded = False


class Document:
	"""
	A dictionary read from decoded text: meta, warnings, and (names, HTML)
	for each article.

	As in the Go reader, the text is parsed in chunks of about CHUNK_SIZE bytes,
	cut where the parser confirms a top-level heading group starts: a top-level
	heading closes every block, so the chunks parse as the whole text does. The
	first pass reads the block structure; headings are read when every link
	reference definition is known, and each chunk is parsed again for its
	bodies when iteration reaches it.

	The text is never held whole: f holds it, as UTF-8 of size bytes, and a
	chunk is read from f when it is parsed; cands are where its candidate
	lines start (_index). Close the document when done with it.
	"""

	def __init__(self, f: IO[bytes], size: int, cands: array[int]) -> None:
		self._f, self._size, self._cands = f, size, cands
		check_header(self._head())
		self.meta: dict[str, Any] = {
			"name": "",
			"from": "",
			"to": "",
			"fields": [],
			"description": "",
		}
		self.refs: dict[str, Any] = {}
		self.chunks: list[tuple[int, int]] = []
		self.entries: list[Entry] = []
		# Each warning keyed (chunk, step, line), the order wudict says them in:
		# per chunk, the header's, the swallowed lines', the heading groups'.
		self._warns: list[tuple[tuple[int, int, int], str]] = []
		self._title = ""  # its heading's content
		self._desc = ""  # the description's markdown, "" for none
		start, line = 0, 1
		while start < size:
			end, tokens, stop, text, lines = self._next_chunk(start)
			self._scan(len(self.chunks), tokens, stop, text, line)
			self.chunks.append((start, end))
			line += lines
			start = end
		# Headings read last, with every link reference definition known.
		self.meta["name"] = self._heading_text(self._title)
		if not self.meta["name"]:
			raise FormatError("E-format", "the title on line 1 is empty")
		self._name()
		self._fold()
		self.warnings = [
			f"W-entry: {key[2]}: {msg}"
			for key, msg in sorted(self._warns, key=operator.itemgetter(0))
		]
		if self._desc:
			tokens = parser().parse(self._desc, {"references": self.refs})
			self.meta["description"] = _render(tokens, top_blocks(tokens)[2:])

	def close(self) -> None:
		self._f.close()

	def __enter__(self) -> Self:
		return self

	def __exit__(self, *exc: object) -> None:
		self.close()

	def _read(self, lo: int, hi: int) -> bytes:
		"""The text from offset lo to hi, as UTF-8."""
		self._f.seek(lo)
		b = self._f.read(hi - lo)
		if len(b) != hi - lo:  # the file was cut short while read
			raise OSError(f"wudict markdown: reading the text at {lo}: it ends early")
		return b

	def _text(self, lo: int, hi: int) -> str:
		return self._read(lo, hi).decode("utf-8", "surrogatepass")

	def _line_end(self, at: int) -> int:
		"""The offset after the LF ending the line at at, or the text's size."""
		self._f.seek(at)
		while b := self._f.read(4096):
			if (i := b.find(b"\n")) >= 0:
				return at + i + 1
			at += len(b)
		return self._size

	def _head(self) -> str:
		"""Lines 1-2, of the first HEAD_MAX bytes, as Go reads them (R3.1)."""
		b = self._read(0, min(self._size, HEAD_MAX))
		if (i := b.find(b"\n")) >= 0 and (j := b.find(b"\n", i + 1)) >= 0:
			return b[:j].decode("utf-8", "surrogatepass")
		return b.decode("utf-8", "replace")  # cut short: maybe within a character

	def _next_chunk(self, start: int) -> tuple[int, list[Token], int | None, str, int]:
		"""
		Where the chunk from start ends; the tokens it was confirmed with
		(which may run on into the next chunk), the token it stops at and the
		text they were parsed from; and how many lines the chunk has.
		"""
		cands = self._cands
		k = bisect.bisect_left(cands, start + max(CHUNK_SIZE, 1))
		while k < len(cands):
			c = cands[k]
			b = self._read(start, self._line_end(c))
			text = b.decode("utf-8", "surrogatepass")
			tokens = block_parse(text, self.refs)
			blocks = top_blocks(tokens)
			line = b.count(b"\n", 0, c - start)
			t = tokens[blocks[-1][0]]
			if _is_h2(t) and _token_map(t)[0] == line:
				g = len(blocks) - 1
				while g > 0 and _is_h2(tokens[blocks[g - 1][0]]):
					g -= 1
				if g > 0:  # the group starts after the chunk's start
					n = _token_map(tokens[blocks[g][0]])[0]
					return start + _offset(b, n), tokens, blocks[g][0], text, n
			# Inside a block, or not a group's first heading: the window
			# doubles, so the work stays linear.
			k = bisect.bisect_left(cands, max(c + 1, start + 2 * (c - start)))
		text = self._text(start, self._size)
		return self._size, block_parse(text, self.refs), None, text, text.count("\n")

	def _scan_swallowed(
		self,
		ci: int,
		tokens: list[Token],
		blocks: list[tuple[int, int]],
		chunk: str,
		line0: int,
	) -> None:
		"""R3.5: a line that would start an entry, inside an HTML block, is content."""
		lines = None
		for a, _ in blocks:
			if (
				tokens[a].type == "html_block"
				and _token_map(tokens[a])[1] - _token_map(tokens[a])[0] > 1
			):
				lines = lines or chunk.split("\n")
				l0, l1 = _token_map(tokens[a])
				for k in range(l0 + 1, l1):
					if _CANDIDATE.match(lines[k]):
						self._warns.append(
							((ci, 1, line0 + k), _swallowed(lines[k], line0 + l0))
						)

	def _scan_see(
		self,
		tokens: list[Token],
		blocks: list[tuple[int, int]],
		body: int,
		i: int,
		chunk: str,
	) -> str:
		t = tokens[blocks[body][0]]
		if not (
			i - body == 1
			and t.type == "paragraph_open"
			and _token_map(t)[1] - _token_map(t)[0] == 1
			and tokens[blocks[body][0] + 1].content.startswith("see:")
		):
			return ""
		lines = chunk.split("\n")
		# the line as written, without its indentation (R3.6)
		m = re.match("see:[ \t](.*)", lines[_token_map(t)[0]].lstrip(" \t"))
		return m[1].strip(" \t") if m else ""

	def _scan_groups(  # noqa: PLR0913
		self,
		ci: int,
		tokens: list[Token],
		blocks: list[tuple[int, int]],
		chunk: str,
		line0: int,
		i: int,
	) -> None:
		group = 0
		while i < len(blocks):
			at = tokens[blocks[i][0]]
			heads = []
			while i < len(blocks) and _is_h2(tokens[blocks[i][0]]):
				heads.append(tokens[blocks[i][0] + 1].content)
				i += 1
			body = i
			while i < len(blocks) and not _is_h2(tokens[blocks[i][0]]):
				i += 1
			line = line0 + _token_map(at)[0]
			if body == i:
				self._warns.append(
					((ci, 2, line), "heading group without a body; skipped")
				)
			else:
				see = self._scan_see(tokens, blocks, body, i, chunk)
				self.entries.append(Entry(heads, ci, group, line, see))
			group += 1

	def _scan(
		self, ci: int, tokens: list[Token], stop: int | None, chunk: str, line0: int
	) -> None:
		"""Read a chunk's heading groups (R3.5), and the header in the first."""
		blocks = top_blocks(tokens, stop)
		i = self._header(tokens, blocks, stop, chunk) if ci == 0 else 0
		self._scan_swallowed(ci, tokens, blocks, chunk, line0)
		self._scan_groups(ci, tokens, blocks, chunk, line0, i)

	def _header_check(self, tokens: list[Token], blocks: list[tuple[int, int]]) -> Token:
		t = tokens[0]
		if t.type != "heading_open" or t.tag != "h1":
			raise FormatError("E-format", "line 1 must be `# ` and the dictionary title")
		self._title = tokens[1].content  # read again once every definition is known
		if not self._heading_text(self._title):
			raise FormatError("E-format", "the title on line 1 is empty")
		if len(blocks) > 1 and tokens[blocks[1][0]].markup in {"-", "="}:
			raise FormatError(
				"E-format",
				"the header must end at a blank line: "
				"the `---` or `===` line under it makes it a heading",
			)
		if (
			len(blocks) < 2
			or (p := tokens[blocks[1][0]]).type != "paragraph_open"
			or _token_map(p)[0] != 1
		):
			raise FormatError(
				"E-format", "line 2 must be `wudict: 1`, directly under the title"
			)
		return p

	def _header_fields(self, chunk: str, p: Token) -> None:
		meta = self.meta
		for i, ln in enumerate(head_lines(chunk, _token_map(p)[1])[1:], 2):
			kv = parse_field(
				ln.lstrip(" \t")
			)  # a paragraph line, without its indentation
			if not kv:
				msg = (
					f"header line {i} is not `key: value`; it and the rest of the header"
				)
				self._warns.append(((0, 0, i), msg + " are ignored"))
				break
			k, v = kv
			if k in {"from", "to"}:
				meta[k] = meta[k] or v
			elif k != "wudict":
				meta["fields"].append((k, v))

	def _header_desc(
		self,
		tokens: list[Token],
		blocks: list[tuple[int, int]],
		stop: int | None,
		chunk: str,
	) -> int:
		i = 2
		while i < len(blocks) and not _is_h2(tokens[blocks[i][0]]):
			i += 1
		if i > 2:  # the first chunk with no stop is the whole text
			first = blocks[i][0] if i < len(blocks) else stop
			self._desc = (
				chunk
				if first is None
				else chunk[: _offset(chunk, _token_map(tokens[first])[0])]
			)
		return i

	def _header(
		self,
		tokens: list[Token],
		blocks: list[tuple[int, int]],
		stop: int | None,
		chunk: str,
	) -> int:
		"""
		Read the header (R3.1-R3.3) from the first chunk's tokens and text;
		the index of the first entry's block.
		"""
		p = self._header_check(tokens, blocks)
		self._header_fields(chunk, p)
		return self._header_desc(tokens, blocks, stop, chunk)

	def _heading_text(self, content: str) -> str:
		if not _INLINE_SYNTAX.search(content):
			return content
		md = parser()
		children: list[Token] = []
		md.inline.parse(content, md, {"references": self.refs}, children)
		return plain(children).strip(" \t")

	def _name(self) -> None:
		"""Each entry's names, read with every reference definition known."""
		kept = []
		for e in self.entries:
			names: list[str] = []
			for c in e.names:
				if (t := self._heading_text(c)) and t not in names:
					names.append(t)
			if names:
				e.names = names
				kept.append(e)
			else:
				self._warns.append(
					((e.chunk, 2, e.line), "entry without a headword; skipped")
				)
		self.entries = kept

	def _fold(self) -> None:
		"""
		R3.6: a redirect's names become aliases of every article its target
		names, exactly or else ignoring case.
		"""
		exact: dict[str, list[Entry]] = {}
		folded: dict[str, list[Entry]] = {}
		for e in self.entries:
			if not e.see:
				for n in e.names:
					exact.setdefault(n, []).append(e)
					folded.setdefault(go_lower(n), []).append(e)
		for e in self.entries:
			if e.see and (targets := exact.get(e.see) or folded.get(go_lower(e.see))):
				e.folded = True
				for a in targets:
					a.names += [n for n in e.names if n not in a.names]

	def __iter__(self) -> Iterator[tuple[list[str], str]]:
		"""(names, HTML) of each article, in file order."""
		cur, groups = -1, []
		for e in self.entries:
			if e.folded:
				continue
			if e.see:
				href = go_html_escape(ENTRY_SCHEME + enc_target(e.see))
				yield e.names, f'<p><a href="{href}">{go_html_escape(e.see)}</a></p>\n'
				continue
			if e.chunk != cur:
				cur = e.chunk
				s, end = self.chunks[cur]
				tokens = parser().parse(self._text(s, end), {"references": self.refs})
				groups = list(_bodies(tokens, top_blocks(tokens), cur == 0))
			yield e.names, _render(*groups[e.group])

	def __len__(self) -> int:
		return sum(not e.folded for e in self.entries)


def _offset(s: str | bytes, line: int) -> int:
	"""Where the line-th line of s starts, in s's units."""
	lf, at = "\n" if isinstance(s, str) else b"\n", 0
	for _ in range(line):
		at = s.index(lf, at) + 1  # type: ignore[arg-type]
	return at


def _bodies(
	tokens: list[Token], blocks: list[tuple[int, int]], first: bool
) -> Iterator[tuple[list[Token], list[tuple[int, int]]]]:
	"""(tokens, body blocks) of each heading group."""
	i = 0
	if first:
		i = 2
		while i < len(blocks) and not _is_h2(tokens[blocks[i][0]]):
			i += 1
	while i < len(blocks):
		while i < len(blocks) and _is_h2(tokens[blocks[i][0]]):
			i += 1
		body = i
		while i < len(blocks) and not _is_h2(tokens[blocks[i][0]]):
			i += 1
		yield tokens, blocks[body:i]


def _render(tokens: list[Token], blocks: list[tuple[int, int]]) -> str:
	if not blocks:
		return ""
	md = parser()
	text: str = md.renderer.render(
		tokens[blocks[0][0] : blocks[-1][1] + 1], md.options, {}
	)
	return text


CHUNK_SIZE = 1 << 20


def read_text(text: str) -> Document:
	"""A dictionary from decoded text (decode); raises FormatError."""
	b = text.encode("utf-8", "surrogatepass")
	return Document(io.BytesIO(b), *_index((b,)))


def read_file(path: str) -> Document:
	"""
	A dictionary from a file, gzip-compressed (`.gz`, `.dz`) or not, its text
	read a chunk at a time (_open); raises FormatError. Close it when done.
	"""
	f, size, cands = _open(path)
	try:
		return Document(f, size, cands)
	except BaseException:
		f.close()
		raise
