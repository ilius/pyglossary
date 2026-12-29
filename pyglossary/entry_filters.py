"""
Entry filter classes for glossary conversion.

Each filter subclasses ``EntryFilter``, implements ``run(entry)`` — returning a
modified entry or ``None`` to skip it — and may override ``prepare()`` to set up
state once glossary info is available. Filters are registered in
``entryFiltersRules`` and toggled from glossary config (e.g. ``lower``,
``remove_html``, ``prevent_duplicate_terms``).

A filter that needs to emit additional entries (such as ``DataEntry`` resources)
can queue them and implement ``popExtraEntries()``; the glossary yields them
alongside the filtered entry without changing the ``run`` signature.

Built-in filters cover whitespace trimming, HTML cleanup, Markdown→HTML, RTL
definitions, Arabic diacritics, duplicate-term prevention, regex skips, and
debug helpers such as ``ShowMaxMemoryUsage``.
"""

from __future__ import annotations

import logging
import re
import typing
from typing import TYPE_CHECKING

from . import core
from .utils.text_utils import fixUtf8Str

if TYPE_CHECKING:
	from .langs import Lang
	from .stubs.glossary_types import Callable, EntryType


__all__ = [
	"EntryFilter",
	"EntryFilterType",
	"ExtractInlineHtmlImages",
	"MarkdownToHtml",
	"PreventDuplicateTerms",
	"RemoveHtmlTagsAll",
	"ShowMaxMemoryUsage",
	"SkipTermRegex",
	"StripFullHtml",
	"entryFiltersRules",
]


log = logging.getLogger("pyglossary")


class _GlossaryType(typing.Protocol):
	"""Internal glossary type."""

	@property
	def sourceLang(self) -> Lang | None: ...

	@property
	def targetLang(self) -> Lang | None: ...

	def progress(self, pos: int, total: int, unit: str = "entries") -> None: ...

	def __len__(self) -> int: ...

	def newDataEntry(self, fname: str, data: bytes) -> EntryType: ...


class EntryFilterType(typing.Protocol):
	"""Entry Filter Type."""

	name: str = ""
	desc: str = ""
	falseComment: str = ""

	def __init__(self, glos: _GlossaryType) -> None:
		raise NotImplementedError

	def prepare(self) -> None:
		raise NotImplementedError

	def run(self, entry: EntryType) -> EntryType | None:
		raise NotImplementedError

	def popExtraEntries(self) -> list[EntryType]:
		raise NotImplementedError


class EntryFilter:
	"""Entry Filter base class."""

	name: str = ""
	desc: str = ""
	falseComment: str = ""

	def __init__(self, glos: _GlossaryType) -> None:
		self.glos = glos
		self._extraEntries: list[EntryType] = []

	def prepare(self) -> None:
		"""Run this after glossary info is set and ready."""

	def run(self, entry: EntryType) -> EntryType | None:  # noqa: PLR6301
		"""
		Return an Entry object, or None to skip.

		may return the same `entry`,
		or modify and return it,
		or return a new Entry object.
		"""
		return entry

	def popExtraEntries(self) -> list[EntryType]:
		"""Return and clear extra entries queued by ``run``."""
		extraEntries = getattr(self, "_extraEntries", [])
		self._extraEntries = []
		return extraEntries


class TrimWhitespaces(EntryFilter):
	"""
	Trim Whitespaces.
	Remove leading/trailing whitespaces from term(s) and definition
	"""

	name = "trim_whitespaces"
	desc = "Remove leading/trailing whitespaces from term(s) and definition"

	def run(self, entry: EntryType) -> EntryType | None:  # noqa: PLR6301
		entry.strip()
		entry.replace("\r", "")
		return entry


class SkipEmptyTermFilter(EntryFilter):
	"""Skip entries with empty terms."""

	name = "skip_empty_term"
	desc = "Skip entries with empty terms"

	def run(self, entry: EntryType) -> EntryType | None:  # noqa: PLR6301
		if not entry.s_term:
			return None
		return entry


class SkipEmptyDefiFilter(EntryFilter):
	"""Skip entries with empty definition."""

	name = "skip_empty_defi"
	desc = "Skip entries with empty definition"

	def run(self, entry: EntryType) -> EntryType | None:  # noqa: PLR6301
		if not entry.defi:
			return None
		return entry


class RemoveEmptyAndDuplicateAltTerms(EntryFilter):
	"""Remove empty and Duplicate alternate terms."""

	name = "remove_empty_dup_alt_terms"
	desc = "Remove empty and duplicate alternate terms"

	def run(self, entry: EntryType) -> EntryType | None:  # noqa: PLR6301
		entry.removeEmptyAndDuplicateAltTerms()
		if not entry.l_term:
			return None
		return entry


class FixUnicode(EntryFilter):
	"""Fix Unicode errors in term(s) and definition."""

	name = "utf8_check"
	desc = "Fix Unicode in term(s) and definition"
	falseComment = "Do not fix Unicode in term(s) and definition"

	def run(self, entry: EntryType) -> EntryType | None:  # noqa: PLR6301
		entry.editFuncTerm(fixUtf8Str)
		entry.editFuncDefi(fixUtf8Str)
		return entry


class LowerTerm(EntryFilter):
	"""Lowercase term(s)."""

	name = "lower"
	desc = "Lowercase term(s)"
	falseComment = "Do not lowercase terms before writing"

	def __init__(self, glos: _GlossaryType) -> None:
		EntryFilter.__init__(self, glos)
		self._re_term_ref = re.compile("href=[\"'](bword://[^\"']+)[\"']")

	def lowerTermRefs(self, defi: str) -> str:
		return self._re_term_ref.sub(
			lambda m: m.group(0).lower(),
			defi,
		)

	def run(self, entry: EntryType) -> EntryType | None:
		entry.editFuncTerm(str.lower)
		entry.editFuncDefi(self.lowerTermRefs)
		return entry


class RTLDefi(EntryFilter):
	"""Make definitions right-to-left."""

	name = "rtl"
	desc = "Make definition right-to-left"

	def run(self, entry: EntryType) -> EntryType | None:  # noqa: PLR6301
		entry.editFuncDefi(lambda defi: f'<div dir="rtl">{defi}</div>')
		return entry


class MarkdownToHtml(EntryFilter):
	"""
	Markdown To HTML.
	Treat plaintext definitions as markdown and convert them to HTML
	"""

	name = "md_to_html"
	desc = "Treat plaintext definitions as markdown and convert them to HTML"

	def run(self, entry: EntryType) -> EntryType | None:  # noqa: PLR6301
		if entry.defiFormat != "m":
			return entry
		import mistune

		entry.editFuncDefi(mistune.html)
		entry.defiFormat = "h"
		return entry


class RemoveHtmlTagsAll(EntryFilter):
	"""Remove all HTML tags (not their contents) from definition."""

	name = "remove_html_all"
	desc = "Remove all HTML tags (not their contents) from definition"

	def __init__(
		self,
		glos: _GlossaryType,  # noqa: ARG002
	) -> None:
		self._p_pattern = re.compile(
			"<p( [^<>]*?)?>(.*?)</p>",
			re.DOTALL,
		)
		self._div_pattern = re.compile(
			"<div( [^<>]*?)?>(.*?)</div>",
			re.DOTALL,
		)
		self._br_pattern = re.compile(
			"<br[ /]*>",
			re.IGNORECASE,
		)

	def run(self, entry: EntryType) -> EntryType | None:
		from bs4 import BeautifulSoup

		def fixStr(st: str) -> str:
			st = self._p_pattern.sub("\\2\n", st)
			# if there is </p> left without opening, replace with <br>
			st = st.replace("</p>", "\n")

			st = self._div_pattern.sub("\\2\n", st)
			# if there is </div> left without opening, replace with <br>
			st = st.replace("</div>", "\n")

			st = self._br_pattern.sub("\n", st)
			st = BeautifulSoup(st, "lxml").text
			st = st.strip()
			return st  # noqa: RET504

		entry.editFuncDefi(fixStr)
		return entry


class ExtractInlineHtmlImages(EntryFilter):
	"""Extract inline images (base64 and SVG) from HTML definitions."""

	name = "extract_inline_html_images"
	desc = "Extract inline images (base64 and SVG) from HTML definitions"
	falseComment = "Do not extract inline images from HTML definitions"

	def __init__(self, glos: _GlossaryType) -> None:
		EntryFilter.__init__(self, glos)
		self._fnameSet: set[str] = set()

	def _extract(self, defi: str) -> str:
		from .utils.image_utils import extractInlineHtmlImageData

		defi, images = extractInlineHtmlImageData(defi)
		for imgFname, imgData in images:
			if imgFname in self._fnameSet:
				continue
			self._fnameSet.add(imgFname)
			self._extraEntries.append(self.glos.newDataEntry(imgFname, imgData))
		return defi

	def run(self, entry: EntryType) -> EntryType | None:
		if entry.isData():
			return entry
		entry.detectDefiFormat()
		if entry.defiFormat != "h":
			return entry
		entry.editFuncDefi(self._extract)
		return entry


class RemoveHtmlTags(EntryFilter):
	"""Remove given comma-separated HTML tags (not their contents) from definition."""

	name = "remove_html"
	desc = "Remove given comma-separated HTML tags (not their contents) from definition"

	def __init__(self, glos: _GlossaryType, tagsStr: str) -> None:
		tags = tagsStr.split(",")
		self.glos = glos
		self.tags = tags
		tagsRE = "|".join(self.tags)
		self.pattern = re.compile(f"</?({tagsRE})( [^>]*)?>")

	def run(self, entry: EntryType) -> EntryType | None:
		def fixStr(st: str) -> str:
			return self.pattern.sub("", st)

		entry.editFuncDefi(fixStr)
		return entry


class StripFullHtml(EntryFilter):
	"""Replace a full HTML document with its body."""

	name = "strip_full_html"
	desc = "Replace a full HTML document with its body"

	def __init__(
		self,
		glos: _GlossaryType,  # noqa: ARG002
		errorHandler: Callable[[EntryType, str], None] | None,
	) -> None:
		self._errorHandler = errorHandler

	def run(self, entry: EntryType) -> EntryType | None:
		err = entry.stripFullHtml()
		if err and self._errorHandler:
			self._errorHandler(entry, err)
		return entry


class NormalizeHtml(EntryFilter):
	"""Normalize HTML tags in definition."""

	name = "normalize_html"
	desc = "Normalize HTML tags in definition (WIP)"

	_tags = (
		"a",
		"font",
		"i",
		"b",
		"u",
		"p",
		"sup",
		"div",
		"span",
		"table",
		"tr",
		"th",
		"td",
		"ul",
		"ol",
		"li",
		"img",
		"br",
		"hr",
	)

	def __init__(
		self,
		glos: _GlossaryType,  # noqa: ARG002
	) -> None:
		log.info("Normalizing HTML tags")
		# FIXME: the pattern stops at the first ">" even inside a quoted
		# attribute value, so a tag like <A TITLE="a>b" CLASS=X> is matched
		# only up to the ">" inside the quote; attributes after it are left
		# unlowercased (and the quote handler sees an unclosed quote).
		self._pattern = re.compile(
			"(" + "|".join(rf"</?{tag}[^<>]*?>" for tag in self._tags) + ")",
			re.DOTALL | re.IGNORECASE,
		)

	@staticmethod
	def _subLower(m: re.Match[str]) -> str:
		# Lowercase only the tag and attribute names. Attribute values are
		# case-sensitive (class names, ids, <a href="bword://..."> targets),
		# so quoted and unquoted values are copied through unchanged.
		tag = m.group(0)
		i = 2 if tag.startswith("</") else 1
		start = i
		while i < len(tag) and (tag[i].isalnum() or tag[i] in "-_:"):
			i += 1
		out = [tag[:start], tag[start:i].lower()]
		expect_value = False
		while i < len(tag):
			c = tag[i]
			if c in "\"'":
				end = tag.find(c, i + 1)
				end = len(tag) if end == -1 else end + 1
				out.append(tag[i:end])
				i = end
				expect_value = False
			elif c == "=":
				out.append(c)
				i += 1
				expect_value = True
			elif c.isspace():
				out.append(c)
				i += 1
			elif expect_value:
				# Unquoted attribute value: copy until whitespace or ">".
				start = i
				while i < len(tag) and not tag[i].isspace() and tag[i] != ">":
					i += 1
				out.append(tag[start:i])
				expect_value = False
			elif c.isalpha() or c in "_:":
				start = i
				while i < len(tag) and (tag[i].isalnum() or tag[i] in "-_:."):
					i += 1
				out.append(tag[start:i].lower())
			else:
				out.append(c)
				i += 1
		return "".join(out)

	def _fixDefi(self, st: str) -> str:
		return self._pattern.sub(self._subLower, st)

	def run(self, entry: EntryType) -> EntryType | None:
		entry.editFuncDefi(self._fixDefi)
		return entry


class SkipDataEntry(EntryFilter):
	"""Skip resources/data files."""

	name = "skip_resources"
	desc = "Skip resources/data files"

	def run(self, entry: EntryType) -> EntryType | None:  # noqa: PLR6301
		if entry.isData():
			return None
		return entry


class LanguageCleanup(EntryFilter):
	"""Apply language-specific cleanup/fixes."""

	name = "lang"
	desc = "Apply language-specific cleanup/fixes"

	def __init__(self, glos: _GlossaryType) -> None:
		EntryFilter.__init__(self, glos)
		self._run_func: Callable[[EntryType], EntryType | None] | None = None

	def prepare(self) -> None:
		langCodes = {
			lang.code
			for lang in (self.glos.sourceLang, self.glos.targetLang)
			if lang is not None
		}
		if "fa" in langCodes:
			self._run_func = self.run_fa
			log.info("Using Persian filter")

	def run_fa(self, entry: EntryType) -> EntryType | None:  # noqa: PLR6301
		from .langs.persian_utils import faEditStr

		entry.editFuncTerm(faEditStr)
		entry.editFuncDefi(faEditStr)
		return entry

	def run(self, entry: EntryType) -> EntryType | None:
		if self._run_func:
			return self._run_func(entry)
		return entry


class PreventDuplicateTerms(EntryFilter):
	"""
	Rename entries whose whole term list repeats an earlier entry's term list.

	Each entry's full list of terms (not individual terms within an entry) is
	compared against the term lists already seen. When the list matches an
	earlier entry, a number is appended to the entry's first term, for
	example ``word`` becomes ``word (2)``, then ``word (3)``.
	"""

	name = "prevent_duplicate_terms"
	desc = (
		"Rename first term of entries whose term list repeats an earlier one, "
		"e.g. word (2)"
	)

	def __init__(self, glos: _GlossaryType) -> None:
		EntryFilter.__init__(self, glos)
		self._termSet: set[bytes] = set()

	@staticmethod
	def _key(terms: list[str]) -> bytes:
		# Join with NUL to avoid the escaping done by joinByBar;
		# terms themselves never contain NUL bytes.
		if len(terms) == 1:
			return terms[0].encode("utf-8")
		return b"\x00".join(term.encode("utf-8") for term in terms)

	def run(self, entry: EntryType) -> EntryType | None:
		if entry.isData():
			return entry

		termSet = self._termSet
		b_term = entry.b_term_nul

		if b_term not in termSet:
			termSet.add(b_term)
			return entry

		l_term = entry.l_term
		head = l_term[0] if l_term else ""
		n = 2
		while True:
			new_l_term = [f"{head} ({n})", *l_term[1:]]
			new_b_term = self._key(new_l_term)
			if new_b_term not in termSet:
				break
			n += 1

		termSet.add(new_b_term)
		entry._term = new_l_term[0] if len(new_l_term) == 1 else new_l_term  # type: ignore
		# use entry.editFuncTerm?

		return entry


class SkipTermRegex(EntryFilter):
	"""Skip entries with any term matching regexp."""

	name = "skip_term_regex"
	desc = "Skip entries with any term matching regexp"

	def __init__(self, glos: _GlossaryType, regexStr: str) -> None:
		EntryFilter.__init__(self, glos)
		try:
			self._pat = re.compile(f"^{regexStr}$")
		except re.error as e:
			raise ValueError(
				f"Invalid skip_term_regex regex: {regexStr!r}: {e}",
			) from e

	def run(self, entry: EntryType) -> EntryType | None:
		if entry.isData():
			return entry
		for term in entry.l_term:
			if self._pat.match(term):
				return None
		return entry


class SkipEntriesWithDuplicateHeadword(EntryFilter):
	"""Skip entries with a duplicate headword (first term)."""

	name = "skip_duplicate_headword"
	desc = "Skip entries with a duplicate headword (first term)"

	def __init__(self, glos: _GlossaryType) -> None:
		EntryFilter.__init__(self, glos)
		self._wset: set[bytes] = set()

	def run(self, entry: EntryType) -> EntryType | None:
		term = entry.l_term[0]
		b_term = term.encode("utf-8")
		if b_term in self._wset:
			return None
		self._wset.add(b_term)
		return entry


class TrimArabicDiacritics(EntryFilter):
	"""Trim Arabic diacritics from headword (first term)."""

	name = "trim_arabic_diacritics"
	desc = "Trim Arabic diacritics from headword (first term)"

	def __init__(self, glos: _GlossaryType) -> None:
		EntryFilter.__init__(self, glos)
		self._pat = re.compile("[\u064b-\u065f]")

	def run(self, entry: EntryType) -> EntryType | None:
		terms = list(entry.l_term)
		hw = terms[0]
		hw_t = self._pat.sub("", hw)
		hw_t = hw_t.replace("\u0622", "\u0627").replace("\u0623", "\u0627")
		if hw_t == hw or not hw_t:
			return entry
		entry._term = [hw_t, *terms]  # type: ignore
		return entry


class UnescapeTermLinks(EntryFilter):
	"""Unescape term/entry links."""

	name = "unescape_word_links"  # used in config, do not change
	desc = "Unescape term/entry links"

	def __init__(self, glos: _GlossaryType) -> None:
		from .utils.html_utils import unescape_unicode

		EntryFilter.__init__(self, glos)
		self._pat = re.compile(
			r'href="bword://[^<>"]*&#?\w+;[^<>"]*"',
			re.IGNORECASE,
		)
		self._unescape = unescape_unicode

	def _sub(self, m: re.Match[str]) -> str:
		return self._unescape(m.group(0))

	def run(self, entry: EntryType) -> EntryType | None:
		if entry.isData():
			return entry
		entry._defi = self._pat.sub(self._sub, entry.defi)  # type: ignore
		return entry


class ShowMaxMemoryUsage(EntryFilter):
	"""Show max memory usage."""

	name = "max_memory_usage"
	desc = "Show max memory usage"
	MAX_TERM_LEN = 30

	def __init__(self, glos: _GlossaryType) -> None:
		import os

		import psutil

		EntryFilter.__init__(self, glos)
		self._process = psutil.Process(os.getpid())
		self._max_mem_usage = 0

	def run(self, entry: EntryType) -> EntryType | None:
		usage = self._process.memory_info().rss // 1024
		if usage > self._max_mem_usage:
			self._max_mem_usage = usage
			term = entry.s_term
			if len(term) > self.MAX_TERM_LEN:
				term = term[: self.MAX_TERM_LEN - 3] + "..."
			core.trace(log, f"MaxMemUsage: {usage:,}, {term=}")
		return entry


entryFiltersRules = [
	(None, True, TrimWhitespaces),
	(None, True, SkipEmptyTermFilter),
	("skip_resources", False, SkipDataEntry),
	("utf8_check", False, FixUnicode),
	("lower", False, LowerTerm),
	("skip_duplicate_headword", False, SkipEntriesWithDuplicateHeadword),
	("skip_term_regex", "", SkipTermRegex),
	("trim_arabic_diacritics", False, TrimArabicDiacritics),
	("rtl", False, RTLDefi),
	("remove_html_all", False, RemoveHtmlTagsAll),
	("remove_html", "", RemoveHtmlTags),
	("extract_inline_html_images", False, ExtractInlineHtmlImages),
	("normalize_html", False, NormalizeHtml),
	("unescape_word_links", False, UnescapeTermLinks),
	(None, True, LanguageCleanup),
	# -------------------------------------
	(None, True, SkipEmptyTermFilter),
	(None, True, SkipEmptyDefiFilter),
	(None, True, RemoveEmptyAndDuplicateAltTerms),
	# -------------------------------------
	# filters that are enabled by plugins using glossary methods:
	("prevent_duplicate_terms", False, PreventDuplicateTerms),
	(None, False, StripFullHtml),
	(None, False, MarkdownToHtml),
	# -------------------------------------
	# filters are added conditionally (other than with config or glossary methods):
	(None, False, ShowMaxMemoryUsage),
]
