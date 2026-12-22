"""
Transform XDXF definitions using a pure-Python event-driven engine.

``XdxfTransformer`` converts XDXF markup (keywords, examples, images, etc.) to
HTML without an XSLT engine — a fallback when ``lxml`` XSLT is unavailable.

The article XML is walked as a flat stream of events (open tag, text, close
tag) and fed to a small state machine, the same pattern as the DSL
transformer. Every event is handled explicitly, so there is no recursive
element-walk bookkeeping:

- text is written verbatim; HTML renderers collapse runs of whitespace like a
  browser, so spaces between inline tags are preserved
- newline becomes ``<br/>`` (or a space in inline contexts such as ``<ex>``)
- leading whitespace after a block-level element is dropped, since a browser
  ignores it there anyway
- inline formatting uses plain ``<font>``/``<b>``/``<i>`` tags so the output
  also renders in limited HTML widgets that do not support CSS

This module is used in plugins.
"""

from __future__ import annotations

import logging
import string
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast
from urllib.parse import quote
from xml.sax.saxutils import escape, quoteattr

from lxml import etree as ET

from pyglossary.langs import langDict
from pyglossary.utils.link_utils import ENTRY_SCHEME, strip_entry_links

if TYPE_CHECKING:
	from collections.abc import Iterator

	from pyglossary.stubs.lxml_types import Element

log = logging.getLogger("pyglossary")

__all__ = [
	"XdxfTransformer",
]

_GRAM_COLOR = "green"
_XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"

# FreeDict's XDXF formatter marks usage and label tags with a class; render
# those as colored badges (white text on a colored background) like its HTML
# formatter, while plain <c> tags keep their XDXF text-color meaning.
_BADGE_CLASSES = frozenset({"usage", "label"})

# XDXF tags whose output is a block-level HTML element (or ends with a line
# break). A browser ignores leading whitespace after such elements, so we
# collapse it instead of turning it into a redundant ``<br/>``.
_BLOCK_TAGS = frozenset(
	{
		"k",
		"def",
		"ex",
		"blockquote",
		"sr",
		"gr",
		"tr",
		"br",
		"div",
	},
)

# Tags whose content is inline text, where newlines render as spaces.
_SPACE_NEWLINE_TAGS = frozenset(
	{
		"ex",
		"deftext",
		"categ",
		"iref",
	},
)

_OPEN_HTML = {
	"u": "<u>",
	"i": "<i>",
	"b": "<b>",
	"sub": "<sub>",
	"sup": "<sup>",
	"tt": "<tt>",
	"big": "<big>",
	"small": "<small>",
	"blockquote": '<div class="m">',
	"sr": '<div class="sr">',
	"k": '<div class="k"><b>',
	"mrkd": '<span class="mrkd"><b>',
	"pos": '<span class="pos"><font color="green"><i>',
	"abr": '<span class="abr"><font color="green"><i>',
	"co": '<span class="co">(',
	"abbr": "<i>",
	"categ": '<span style="background-color: green;">',
	"span": "<span>",
	"div": "<div>",
	"ex_orig": "<i>",
	"ex_tran": "<i>",
	"ex_transl": "<i>",
	"gr": f'<font color="{_GRAM_COLOR}">',
	"opt": " (",
	"tr": "[",
	"br": "<br/>",
}

_HREF_SAFE = string.punctuation


def _urlencode(value: str) -> str:
	"""
	Percent-encode ``value`` for use in an ``href``.

	Matches lxml's HTML serializer, so ``py_transform`` output matches the XSL
	transform: spaces become ``%20`` and non-ASCII bytes are UTF-8-encoded,
	while printable ASCII (including ``/``, ``:``, ``?``, ``#``) is preserved.
	"""
	return quote(value, safe=_HREF_SAFE)


_CLOSE_HTML = {
	"u": "</u>",
	"i": "</i>",
	"b": "</b>",
	"sub": "</sub>",
	"sup": "</sup>",
	"tt": "</tt>",
	"big": "</big>",
	"small": "</small>",
	"blockquote": "</div>",
	"sr": "</div>",
	"ex": "</div>",
	"k": "</b></div>",
	"mrkd": "</b></span>",
	"pos": "</i></font></span>",
	"abr": "</i></font></span>",
	"co": ")</span>",
	"abbr": "</i>",
	"categ": "</span>",
	"span": "</span>",
	"div": "</div>",
	"ex_orig": "</i>",
	"ex_tran": "</i>",
	"ex_transl": "</i>",
	"gr": "</font><br/>",
	"opt": ")",
	"tr": "]<br/>",
}


@dataclass(slots=True)
class _StackItem:
	tag: str
	lastBlock: bool
	payload: str | dict[str, str] = ""
	childDefsInList: bool = False


@dataclass(slots=True)
class _DefInfo:
	nestedCount: int
	hasDeftext: bool
	listTag: str
	attrStr: str
	parentTag: str
	parentInList: bool

	@property
	def childDefsInList(self) -> bool:
		return self.nestedCount > 1

	def openClose(self) -> tuple[str, str]:
		if self.parentTag in {"ar", "div"}:
			return self._blockOpenClose()
		if self.parentTag == "def":
			return self._defOpenClose()
		return self._listOpenClose()

	def _blockOpenClose(self) -> tuple[str, str]:
		if self.nestedCount > 1:
			return f"<{self.listTag}{self.attrStr}>", f"</{self.listTag}>"
		return f"<div{self.attrStr}>", "</div>"

	def _defOpenClose(self) -> tuple[str, str]:
		wrapper = "li" if self.parentInList else "div"
		if self.hasDeftext or self.nestedCount <= 1:
			return f"<{wrapper}{self.attrStr}>", f"</{wrapper}>"
		return (
			f"<{wrapper}{self.attrStr}><{self.listTag}>",
			f"</{self.listTag}></{wrapper}>",
		)

	def _listOpenClose(self) -> tuple[str, str]:
		if not self.hasDeftext and self.nestedCount > 1:
			return f"<li{self.attrStr}><{self.listTag}>", f"</{self.listTag}></li>"
		return f"<li{self.attrStr}>", "</li>"


@dataclass(slots=True)
class _StartEvent:
	tag: str
	attrs: dict[str, str]
	elem: Element


@dataclass(slots=True)
class _TextEvent:
	text: str


@dataclass(slots=True)
class _EndEvent:
	tag: str


def _iter_events(
	elem: Element,
) -> Iterator[_StartEvent | _TextEvent | _EndEvent]:
	"""
	Yield events in document order for ``elem``.

	Three kinds of events are yielded: ``_StartEvent`` (with tag, attrs and
	element), ``_TextEvent`` (with the text) and ``_EndEvent`` (with the tag).
	"""
	yield _StartEvent(
		tag=cast("str", elem.tag),
		attrs=cast("dict[str, str]", elem.attrib),
		elem=elem,
	)
	if elem.text:
		yield _TextEvent(text=elem.text)
	for child in elem:
		yield from _iter_events(child)
		if child.tail:
			yield _TextEvent(text=child.tail)
	yield _EndEvent(tag=cast("str", elem.tag))


class XdxfTransformer:
	"""Xdxf Transformer."""

	_gram_color: str = _GRAM_COLOR
	_pron_color: str = "gray"
	_example_padding: int = 10

	def __init__(
		self,
		encoding: str = "utf-8",
		auto_rtl: bool = True,
		example_padding: int = 10,
		pron_color: str = "gray",
		gram_color: str = _GRAM_COLOR,
	) -> None:
		self._encoding = encoding
		self._auto_rtl = auto_rtl
		self._example_padding = example_padding
		self._pron_color = pron_color
		self._gram_color = gram_color
		# state, reset by ``transform``:
		self._out: list[str] = []
		self._stack: list[_StackItem] = []
		self._buf: str | None = None

	def _langAttrs(self, attrs: dict[str, str]) -> str:
		lang = attrs.get(_XML_LANG) or attrs.get("lang")
		direction = attrs.get("dir")
		result = ""
		if lang:
			result = f" lang={quoteattr(lang)}"
			if not direction and self._auto_rtl:
				langObj = langDict[lang.split("-")[0].lower()]
				if langObj:
					direction = "rtl" if langObj.rtl else "ltr"
		if direction:
			result += f" dir={quoteattr(direction)}"
		return result

	@staticmethod
	def _withAttrs(openHtml: str, attrStr: str) -> str:
		if not attrStr:
			return openHtml
		if openHtml.endswith("/>"):
			return openHtml[:-2] + attrStr + "/>"
		if openHtml.endswith(">"):
			return openHtml[:-1] + attrStr + ">"
		return openHtml

	@staticmethod
	def tostring(elem: Element) -> str:
		return (
			ET.tostring(
				elem,
				method="html",
				pretty_print=True,
			)
			.decode("utf-8")
			.strip()
		)

	def _writeSep(self, parentTag: str) -> None:
		self._out.append("<br/>" if parentTag not in _SPACE_NEWLINE_TAGS else " ")

	def _onText(self, text: str) -> None:
		item = self._stack[-1]
		if item.lastBlock:
			text = text.lstrip(" \t\r\n\f\v")
		if text.startswith("\n"):
			self._writeSep(item.tag)
			text = text.lstrip("\n")
		lines = [line for line in text.split("\n") if line]
		for index, line in enumerate(lines):
			if index > 0:
				self._writeSep(item.tag)
			if self._buf is not None:
				self._buf += line
			else:
				self._out.append(escape(line))
		item.lastBlock = False

	def _onDefStart(self, tag: str, elem: Element) -> None:
		parent = self._stack[-1] if self._stack else None
		nestedCount = sum(1 for c in elem if c.tag == "def")
		info = _DefInfo(
			nestedCount=nestedCount,
			hasDeftext=any(c.tag == "deftext" for c in elem),
			listTag="ul" if nestedCount == 2 else "ol",
			attrStr=self._langAttrs(cast("dict[str, str]", elem.attrib)),
			parentTag=parent.tag if parent else "",
			parentInList=parent is not None and parent.childDefsInList,
		)
		openHtml, closeHtml = info.openClose()
		self._out.append(openHtml)
		self._stack.append(
			_StackItem(
				tag=tag,
				lastBlock=True,
				payload=closeHtml,
				childDefsInList=info.childDefsInList,
			)
		)

	def _startCTag(self, tag: str, attrs: dict[str, str]) -> None:
		cssClass = attrs.get("class")
		if cssClass in _BADGE_CLASSES:
			openHtml = (
				f'<span class="{cssClass}" '
				f'style="color:white;background:{attrs.get("c") or "transparent"};'
				f'padding-left:3px;padding-right:3px;border-radius:0.5ex;">'
			)
			closeHtml = "</span>"
		else:
			openHtml = f'<font color="{attrs.get("c", self._gram_color)}">'
			closeHtml = "</font>"
		self._out.append(self._withAttrs(openHtml, self._langAttrs(attrs)))
		self._stack.append(_StackItem(tag=tag, lastBlock=True, payload=closeHtml))

	def _onStart(self, tag: str, attrs: dict[str, str], elem: Element) -> None:
		if tag in {"kref", "iref"}:
			self._startRef(tag, attrs)
		elif tag == "def":
			self._onDefStart(tag, elem)
		elif tag == "ex":
			self._startExample(tag, attrs)
		elif tag == "c":
			self._startCTag(tag, attrs)
		elif tag == "tr":
			self._startTranscription(tag, attrs)
		elif tag == "img":
			self._startImg(tag, attrs)
		elif tag in {"nu", "rref"}:
			# empty markers / skipped tags: render nothing
			self._stack.append(_StackItem(tag=tag, lastBlock=False))
		else:
			self._startDefault(tag, attrs)

	def _startRef(self, tag: str, attrs: dict[str, str]) -> None:
		# buffer the link text so the href can fall back to it
		self._stack.append(
			_StackItem(
				tag=tag,
				lastBlock=False,
				payload=dict(attrs),
			)
		)
		self._buf = ""

	def _startExample(self, tag: str, attrs: dict[str, str]) -> None:
		openHtml = (
			f'<div class="example" style="padding: {self._example_padding}px 0px;">'
		)
		self._out.append(self._withAttrs(openHtml, self._langAttrs(attrs)))
		self._stack.append(_StackItem(tag=tag, lastBlock=True, payload="</div>"))

	def _startTranscription(self, tag: str, attrs: dict[str, str]) -> None:
		if self._pron_color:
			openHtml = f'/<font color="{self._pron_color}">'
			closeHtml = "</font>/<br/>"
		else:
			openHtml = "/"
			closeHtml = "/<br/>"
		self._out.append(self._withAttrs(openHtml, self._langAttrs(attrs)))
		self._stack.append(_StackItem(tag=tag, lastBlock=True, payload=closeHtml))

	def _startImg(self, tag: str, attrs: dict[str, str]) -> None:
		attrStr = "".join(
			f" {key}={quoteattr(value)}"
			for key, value in attrs.items()
			if key != _XML_LANG
		)
		openHtml = self._withAttrs(f"<img{attrStr}/>", self._langAttrs(attrs))
		self._out.append(openHtml)
		self._stack.append(_StackItem(tag=tag, lastBlock=False))

	def _startDefault(self, tag: str, attrs: dict[str, str]) -> None:
		openHtml = _OPEN_HTML.get(tag)
		if openHtml is not None:
			if tag in {"pos", "abr", "gr", "categ"}:
				openHtml = openHtml.replace("green", self._gram_color)
			openHtml = self._withAttrs(openHtml, self._langAttrs(attrs))
			self._out.append(openHtml)
		self._stack.append(
			_StackItem(
				tag=tag,
				lastBlock=True,
				payload=_CLOSE_HTML.get(tag, ""),
			)
		)

	def _onEnd(self) -> None:
		item = self._stack.pop()
		if item.tag in {"kref", "iref"}:
			attrs = item.payload
			assert isinstance(attrs, dict)
			buf = self._buf or ""
			self._buf = None
			langAttrs = self._langAttrs(attrs)
			if item.tag == "kref":
				if not buf:
					log.warning("kref with no text")

				href = strip_entry_links(attrs.get("k", buf))
				self._out.append(
					'<a class="kref" href='
					f"{quoteattr(ENTRY_SCHEME + _urlencode(href))}{langAttrs}>"
					f"{escape(buf)}</a>"
				)
			else:
				href = _urlencode(attrs.get("href", buf))
				if href.endswith((".mp3", ".wav", ".aac", ".ogg")):
					self._out.append(
						f'<a class="iref" href={quoteattr(href)}{langAttrs}>🔊</a>',
					)
				else:
					self._out.append(
						f'<a class="iref" href={quoteattr(href)}{langAttrs}>'
						f"{escape(buf)}</a>",
					)
			isBlock = False
		else:
			if isinstance(item.payload, str) and item.payload:
				self._out.append(item.payload)
			isBlock = item.tag in _BLOCK_TAGS
		if self._stack:
			self._stack[-1].lastBlock = isBlock

	def transform(self, article: Element) -> str:
		self._out = []
		self._stack = []
		self._buf = None
		for event in _iter_events(article):
			if isinstance(event, _StartEvent):
				self._onStart(event.tag, event.attrs, event.elem)
			elif isinstance(event, _TextEvent):
				self._onText(event.text)
			else:
				self._onEnd()
		return '<div class="article">' + "".join(self._out) + "</div>"

	def transformByInnerString(self, articleInnerStr: str) -> str:
		try:
			article = ET.fromstring(f"<ar>{articleInnerStr}</ar>")
		except Exception as e:
			log.error(f"ignoring bad xdxf: {articleInnerStr}\n{e}")
			return articleInnerStr

		return self.transform(article)
