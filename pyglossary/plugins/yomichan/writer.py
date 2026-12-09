"""
Write Yomichan browser-extension term bank ZIP packages.

Packages sorted glossary entries into JSON term banks and bundles them in a
``.zip`` archive. Splits large banks, writes index metadata, and applies
Yomichan pitch-accent and structured-definition options.
"""

from __future__ import annotations

import json
import os
import re
from os.path import join
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
	from collections.abc import Generator, Sequence

	from pyglossary.stubs.glossary_types import EntryType, WriterGlossaryType

__all__ = ["Writer"]


def _isKana(char: str) -> bool:
	assert len(char) == 1
	val = ord(char)
	return (
		0x3040 <= val <= 0x309F  # Hiragana
		or 0x30A0 <= val <= 0x30FF  # Katakana (incl. center dot)
		or 0xFF65 <= val <= 0xFF9F  # Half-width Katakana (incl. center dot)
	)


def _isKanji(char: str) -> bool:
	assert len(char) == 1
	val = ord(char)
	return (
		0x3400 <= val <= 0x4DBF  # CJK Unified Ideographs Extension A
		or 0x4E00 <= val <= 0x9FFF  # CJK Unified Ideographs
		or 0xF900 <= val <= 0xFAFF  # CJK Compatibility Ideographs
		or 0x20000 <= val <= 0x2A6DF  # CJK Unified Ideographs Extension B
		or 0x2A700 <= val <= 0x2B73F  # CJK Unified Ideographs Extension C
		or 0x2B740 <= val <= 0x2B81F  # CJK Unified Ideographs Extension D
		or 0x2F800 <= val <= 0x2FA1F  # CJK Compatibility Ideographs Supplement
	)


def _uniqueList(lst: Sequence[str]) -> list[str]:
	seen: set[str] = set()
	result: list[str] = []
	for elem in lst:
		if elem not in seen:
			seen.add(elem)
			result.append(elem)

	return result


def _compilePat(pattern: str, flags: int = 0) -> re.Pattern[str] | None:
	if not pattern:
		return None
	return re.compile(pattern, flags)


def _findAll(pattern: re.Pattern[str], text: str) -> list[str]:
	result: list[str] = []
	for match in pattern.findall(text):
		if isinstance(match, tuple):
			result.extend(match)
		else:
			result.append(match)
	return result


class Writer:
	"""Write glossary files in Yomichan format."""

	defiFormats = {
		"m": "m",
		"h": "m",
		"x": "m",
		"b": "",  # dropped
	}

	depends = {
		"bs4": "beautifulsoup4",
	}

	_term_bank_size = 10_000
	_term_from_headword_only = True
	_no_term_from_reading = True
	_delete_word_pattern = ""
	_ignore_word_with_pattern = ""
	_alternates_from_word_pattern = ""
	_alternates_from_defi_pattern = ""
	_rule_v1_defi_pattern = ""
	_rule_v5_defi_pattern = ""
	_rule_vs_defi_pattern = ""
	_rule_vk_defi_pattern = ""
	_rule_adji_defi_pattern = ""

	def __init__(self, glos: WriterGlossaryType) -> None:
		self._glos = glos
		self._filename = ""
		# Yomichan technically supports "structured content" that renders to
		# HTML, but it doesn't seem widely used. So here we also strip HTML
		# formatting for simplicity.
		glos.removeHtmlTagsAll()
		self.delete_word_pattern: re.Pattern[str] | None = None
		self.ignore_word_with_pattern: re.Pattern[str] | None = None
		self.alternates_from_word_pattern: re.Pattern[str] | None = None
		self.alternates_from_defi_pattern: re.Pattern[str] | None = None
		self.rules: list[tuple[re.Pattern[str] | None, str]] = []

	def _initPatterns(self) -> None:
		# Write options are applied after the writer is constructed, so the
		# patterns must be compiled here (in ``open``) rather than in ``__init__``.
		self.delete_word_pattern = _compilePat(self._delete_word_pattern)
		self.ignore_word_with_pattern = _compilePat(self._ignore_word_with_pattern)
		self.alternates_from_word_pattern = _compilePat(
			self._alternates_from_word_pattern
		)
		self.alternates_from_defi_pattern = _compilePat(
			self._alternates_from_defi_pattern,
			re.MULTILINE,
		)
		self.rules = [
			(_compilePat(self._rule_v1_defi_pattern, re.MULTILINE), "v1"),
			(_compilePat(self._rule_v5_defi_pattern, re.MULTILINE), "v5"),
			(_compilePat(self._rule_vs_defi_pattern, re.MULTILINE), "vs"),
			(_compilePat(self._rule_vk_defi_pattern, re.MULTILINE), "vk"),
			(_compilePat(self._rule_adji_defi_pattern, re.MULTILINE), "adj-i"),
		]

	def _getInfo(self, key: str) -> str:
		info = self._glos.getInfo(key)
		return info.replace("\n", "<br>")

	def _getAuthor(self) -> str:
		return self._glos.author.replace("\n", "<br>")

	def _getDictionaryIndex(self) -> dict[str, Any]:
		# Schema: https://github.com/FooSoft/yomichan/
		# blob/master/ext/data/schemas/dictionary-index-schema.json
		return {
			"title": self._getInfo("title"),
			"revision": "PyGlossary export",
			"sequenced": True,
			"format": 3,
			"author": self._getAuthor(),
			"url": self._getInfo("website"),
			"description": self._getInfo("description"),
		}

	def _getTermExpressions(self, entry: EntryType) -> list[str]:
		term_expressions = entry.l_term

		if self.alternates_from_word_pattern:
			for term in entry.l_term:
				term_expressions += _findAll(self.alternates_from_word_pattern, term)

		if self.alternates_from_defi_pattern:
			term_expressions += _findAll(
				self.alternates_from_defi_pattern,
				entry.defi,
			)

		return term_expressions

	def _filterTermExpressions(self, term_expressions: list[str]) -> list[str]:
		if self.delete_word_pattern:
			term_expressions = [
				self.delete_word_pattern.sub("", expression)
				for expression in term_expressions
			]

		if self.ignore_word_with_pattern:
			term_expressions = [
				expression
				for expression in term_expressions
				if not self.ignore_word_with_pattern.search(expression)
			]

		return _uniqueList(term_expressions)

	def _getReading(self, entry: EntryType, term_expressions: list[str]) -> str:
		for expression in entry.l_term + term_expressions:
			if all(map(_isKana, expression)):
				return expression
		return ""

	def _applyTermOptions(
		self,
		term_expressions: list[str],
		reading: str,
	) -> list[str]:
		if self._no_term_from_reading and len(term_expressions) > 1:
			term_expressions = [
				expression for expression in term_expressions if expression != reading
			]

		if self._term_from_headword_only:
			term_expressions = term_expressions[:1]

		return term_expressions

	def _getExpressionsAndReadingFromEntry(
		self,
		entry: EntryType,
	) -> tuple[list[str], str]:
		term_expressions = self._filterTermExpressions(self._getTermExpressions(entry))
		reading = self._getReading(entry, term_expressions)
		term_expressions = self._applyTermOptions(term_expressions, reading)

		return term_expressions, reading

	def _getRuleIdentifiersFromEntry(self, entry: EntryType) -> list[str]:
		return [
			rule for pattern, rule in self.rules if pattern and pattern.search(entry.defi)
		]

	def _getTermsFromEntry(
		self,
		entry: EntryType,
		sequenceNumber: int,
	) -> list[list[Any]]:
		termExpressions, reading = self._getExpressionsAndReadingFromEntry(entry)
		ruleIdentifiers = self._getRuleIdentifiersFromEntry(entry)

		# Schema: https://github.com/FooSoft/yomichan/
		# blob/master/ext/data/schemas/dictionary-term-bank-v3-schema.json
		return [
			[
				expression,
				# reading only added if expression contains kanji
				reading if any(map(_isKanji, expression)) else "",
				"",  # definition tags
				" ".join(ruleIdentifiers),
				0,  # score
				[entry.defi],
				sequenceNumber,
				"",  # term tags
			]
			for expression in termExpressions
		]

	def open(self, filename: str) -> None:
		self._filename = filename
		self._initPatterns()
		self._glos.mergeEntriesWithSameHeadwordPlaintext()

	def finish(self) -> None:
		self._filename = ""

	def write(self) -> Generator[None, EntryType, None]:
		direc = self._filename

		os.makedirs(direc, exist_ok=True)

		with open(join(direc, "index.json"), "w", encoding="utf-8") as f:
			json.dump(self._getDictionaryIndex(), f, ensure_ascii=False)

		entryCount = 0
		termBankIndex = 0
		terms: list[list[Any]] = []

		def flushTerms() -> None:
			nonlocal termBankIndex
			if not terms:
				return
			with open(
				join(direc, f"term_bank_{termBankIndex + 1}.json"),
				mode="w",
				encoding="utf-8",
			) as file:
				json.dump(terms, file, ensure_ascii=False)
			terms.clear()
			termBankIndex += 1

		while True:
			entry: EntryType
			entry = yield
			if entry is None:
				break

			if entry.isData():
				continue

			terms += self._getTermsFromEntry(entry, entryCount)
			entryCount += 1
			if len(terms) >= self._term_bank_size:
				flushTerms()

		flushTerms()
