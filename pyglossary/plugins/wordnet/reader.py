# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License version 3
# as published by the Free Software Foundation.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License <http://www.gnu.org/licenses/gpl-3.0.txt>
# for more details.
#
# Copyright (C) 2023 Saeed Rasooli
# Copyright (C) 2015 Igor Tkach
#
# This plugin is based on https://github.com/itkach/wordnet2slob
"""
Read Princeton WordNet lexical database files.

Loads synsets, lemmas, and gloss text from WordNet data and index files. Builds
glossary entries keyed by lemma with sense definitions and part-of-speech tags
derived from WordNet relations.
"""

from __future__ import annotations

import html
import os
import re
import sys
from collections import defaultdict
from os.path import join
from typing import TYPE_CHECKING

from pyglossary.core import log

if TYPE_CHECKING:
	import io
	from collections.abc import Iterator

	from pyglossary.stubs.glossary_types import EntryType, ReaderGlossaryType


__all__ = ["Pointer", "Reader", "SynSet", "WordNet"]


# original expression from
# http://stackoverflow.com/questions/694344/regular-expression-that-matches-between-quotes-containing-escaped-quotes
# "(?:[^\\"]+|\\.)*"
# some examples don't have closing quote which
# make the subn with this expression hang
# _re_quotedText = re.compile(r'"(?:[^"]+|\.)*["|\n]')

# make it a capturing group so that we can get rid of quotes
_re_quotedText = re.compile(r'"([^"]+)"')

_re_ref = re.compile(r"`(\w+)'")


class SynSet:
	"""Syn Set."""

	def __init__(self, line: str | bytes) -> None:
		self.line = line
		if isinstance(line, bytes):
			line = line.decode("utf-8")
		meta, self.gloss = line.split("|")
		self.meta_parts = meta.split()

	@property
	def offset(self) -> int:
		return int(self.meta_parts[0])

	# @property
	# def lex_filenum(self) -> str:
	# 	return self.meta_parts[1]

	@property
	def ss_type(self) -> str:
		return self.meta_parts[2]

	@property
	def w_cnt(self) -> int:
		return int(self.meta_parts[3], 16)

	@property
	def words(self) -> list[str]:
		return [self.meta_parts[4 + 2 * i].replace("_", " ") for i in range(self.w_cnt)]

	@property
	def pointers(self) -> list[Pointer]:
		p_cnt_index = 4 + 2 * self.w_cnt
		p_cnt = self.meta_parts[p_cnt_index]
		pointer_count = int(p_cnt)
		start = p_cnt_index + 1
		return [
			Pointer(*self.meta_parts[start + i * 4 : start + (i + 1) * 4])
			for i in range(pointer_count)
		]

	def __repr__(self) -> str:
		return f"SynSet({self.line!r})"


class PointerSymbols:
	"""Pointer Symbols."""

	n = {
		"!": "Antonyms",
		"@": "Hypernyms",
		"@i": "Instance hypernyms",
		"~": "Hyponyms",
		"~i": "Instance hyponyms",
		"#m": "Member holonyms",
		"#s": "Substance holonyms",
		"#p": "Part holonyms",
		"%m": "Member meronyms",
		"%s": "Substance meronyms",
		"%p": "Part meronyms",
		"=": "Attributes",
		"+": "Derivationally related forms",
		";c": "Domain of synset - TOPIC",
		"-c": "Member of this domain - TOPIC",
		";r": "Domain of synset - REGION",
		"-r": "Member of this domain - REGION",
		";u": "Domain of synset - USAGE",
		"-u": "Member of this domain - USAGE",
		"^": "Also see",
	}

	v = {
		"!": "Antonyms",
		"@": "Hypernyms",
		"~": "Hyponyms",
		"*": "Entailments",
		">": "Cause",
		"^": "Also see",
		"$": "Verb group",
		"+": "Derivationally related forms",
		";c": "Domain of synset - TOPIC",
		";r": "Domain of synset - REGION",
		";u": "Domain of synset - USAGE",
	}

	a = s = {
		"!": "Antonyms",
		"+": "Derivationally related forms",
		"&": "Similar to",
		"<": "Participle of verb",
		"\\": "Pertainyms",
		"=": "Attributes",
		"^": "Also see",
		";c": "Domain of synset - TOPIC",
		";r": "Domain of synset - REGION",
		";u": "Domain of synset - USAGE",
	}

	r = {
		"!": "Antonyms",
		"\\": "Derived from adjective",
		"+": "Derivationally related forms",
		";c": "Domain of synset - TOPIC",
		";r": "Domain of synset - REGION",
		";u": "Domain of synset - USAGE",
		"^": "Also see",
	}


class Pointer:
	"""Pointer."""

	def __init__(self, symbol: str, offset: str, pos: str, source_target: str) -> None:
		self.symbol = symbol
		self.offset = int(offset)
		self.pos = pos
		self.source_target = source_target
		self.source = int(source_target[:2], 16)
		self.target = int(source_target[2:], 16)

	def __repr__(self) -> str:
		return (
			f"Pointer({self.symbol!r}, {self.offset!r}, "
			f"{self.pos!r}, {self.source_target!r})"
		)


class WordNet:
	"""Word Net."""

	article_template = "<span>%s</span>"
	title_template = "<h1>%s</h1>"
	synSetTypes = {
		"n": "n.",
		"v": "v.",
		"a": "adj.",
		"s": "adj. satellite",
		"r": "adv.",
	}

	file2pos = {
		"data.adj": ["a", "s"],
		"data.adv": ["r"],
		"data.noun": ["n"],
		"data.verb": ["v"],
	}

	def __init__(
		self,
		wordnetdir: str,
		gram_color: str,
		word_title: bool = False,
	) -> None:
		self.wordnetdir = wordnetdir
		self.gram_color = gram_color
		self.word_title = word_title
		self.collector: dict[str, list[str]] = defaultdict(list)

	@staticmethod
	def iterlines(dict_dir: str) -> Iterator[str]:
		for name in sorted(os.listdir(dict_dir)):
			if not name.startswith("data."):
				continue
			with open(os.path.join(dict_dir, name), encoding="utf-8") as f:
				for line in f:
					if not line.startswith("  "):
						yield line

	@staticmethod
	def href(word: str) -> str:
		word_html = html.escape(word)
		return f'<a href="{word_html}">{word_html}</a>'

	def _openDataFiles(self) -> dict[str, io.TextIOWrapper]:
		files: dict[str, io.TextIOWrapper] = {}
		for name in os.listdir(self.wordnetdir):
			if not name.startswith("data.") or name not in self.file2pos:
				continue
			f = open(  # noqa: SIM115
				os.path.join(self.wordnetdir, name),
				encoding="utf-8",
			)
			for key in self.file2pos[name]:
				files[key] = f
		return files

	@staticmethod
	def _closeDataFiles(files: dict[str, io.TextIOWrapper]) -> None:
		for file_ in set(files.values()):
			file_.close()

	def _renderGloss(self, synset: SynSet) -> str:
		gloss_with_examples, _ = _re_quotedText.subn(
			lambda x: f'<cite class="ex">{x.group(1)}</cite>',
			html.escape(synset.gloss, quote=False),
		)
		gloss_with_examples, _ = _re_ref.subn(
			lambda x: self.href(x.group(1)),
			gloss_with_examples,
		)
		gram = self.synSetTypes[synset.ss_type]
		gram_color = html.escape(self.gram_color)
		gram_html = f'<font class="pos grammar" color="{gram_color}">{gram}</font>'
		return gram_html + gloss_with_examples

	def _pointerDescription(self, synset: SynSet, symbol: str) -> str:
		try:
			return getattr(PointerSymbols, synset.ss_type)[symbol]
		except KeyError:
			log.warning(
				f"unknown pointer symbol {symbol} for {synset.ss_type} ",
			)
			return symbol

	@staticmethod
	def _readSynset(
		files: dict[str, io.TextIOWrapper],
		pointer: Pointer,
	) -> SynSet:
		data_file = files[pointer.pos]
		data_file.seek(pointer.offset)
		return SynSet(data_file.readline())

	def _collectPointers(
		self,
		synset: SynSet,
		wordIndex: int,
		files: dict[str, io.TextIOWrapper],
	) -> dict[str, list[str]]:
		words = synset.words
		pointers: dict[str, list[str]] = defaultdict(list)
		for pointer in synset.pointers:
			if pointer.source and pointer.target and pointer.source - 1 != wordIndex:
				continue
			symbol = pointer.symbol
			if symbol and symbol[:1] in {";", "-"}:
				continue
			symbol_desc = self._pointerDescription(synset, symbol)
			referenced_synset = self._readSynset(files, pointer)
			if pointer.source == pointer.target == 0:
				referenced_words = [w for w in referenced_synset.words if w not in words]
			else:
				referenced_words = [referenced_synset.words[pointer.target - 1]]
			for referenced_word in referenced_words:
				if referenced_word not in pointers[symbol_desc]:
					pointers[symbol_desc].append(referenced_word)
		return pointers

	def _renderPointers(self, pointers: dict[str, list[str]]) -> str:
		return "".join(
			f'<br/><small class="co">{html.escape(symbol_desc)}:</small> '
			+ ", ".join(self.href(w) for w in referenced_words)
			for symbol_desc, referenced_words in pointers.items()
			if referenced_words
		)

	def _prepareWord(
		self,
		synset: SynSet,
		wordIndex: int,
		word: str,
		gloss: str,
		files: dict[str, io.TextIOWrapper],
	) -> None:
		words = synset.words
		synonyms_links = ", ".join(self.href(w) for w in words if w != word)
		synonyms_str = (
			f'<br/><small class="co">Synonyms:</small> {synonyms_links}'
			if synonyms_links
			else ""
		)
		pointers = self._collectPointers(synset, wordIndex, files)
		pointers_str = self._renderPointers(pointers)
		self.collector[word].append(gloss + synonyms_str + pointers_str)

	def _prepareSynset(
		self,
		files: dict[str, io.TextIOWrapper],
		synset: SynSet,
	) -> None:
		gloss = self._renderGloss(synset)
		for wordIndex, word in enumerate(synset.words):
			self._prepareWord(synset, wordIndex, word, gloss, files)

	def prepare(self) -> None:
		files = self._openDataFiles()
		for lineIndex, line in enumerate(self.iterlines(self.wordnetdir)):
			if lineIndex % 100 == 0 and lineIndex > 0:
				sys.stdout.write(".")
				sys.stdout.flush()
			if not line or not line.strip():
				continue
			self._prepareSynset(files, SynSet(line))
		self._closeDataFiles(files)
		sys.stdout.write("\n")
		sys.stdout.flush()

	def renderArticle(self, title: str, article: str) -> str:
		title_html = self.title_template % html.escape(title) if self.word_title else ""
		return title_html + self.article_template % article

	def process(self) -> Iterator[tuple[str, str]]:
		for title, articles in self.collector.items():
			if not articles:
				log.warning(f"empty articles: {title=}")
				continue

			if len(articles) == 1:
				yield title, self.renderArticle(title, articles[0])
				continue

			yield (
				title,
				self.renderArticle(
					title,
					"<ol>" + "".join(f"<li>{ap}</li>" for ap in articles) + "</ol>",
				),
			)


class Reader:
	"""Read Wordnet glossary files."""

	defiFormats = ["m"]

	useByteProgress = False
	_gram_color: str = "green"
	_word_title: bool = False

	def __init__(self, glos: ReaderGlossaryType) -> None:
		self._glos = glos
		self._filename = ""
		self._entryCount = 0
		self.wordnet: WordNet | None = None

	def countResourceFiles(self) -> int:
		return 0

	def __len__(self) -> int:
		return self._entryCount

	def _readCopyrightLine(self) -> str | None:
		with open(join(self._filename, "index.noun"), encoding="utf-8") as file_:
			for index, line in enumerate(file_):
				if index > 30:
					break
				if " Copyright " in line:
					return line
		return None

	def open(self, filename: str) -> None:
		self._filename = filename

		copyrightLine = self._readCopyrightLine()
		if copyrightLine:
			words = copyrightLine.strip().split(" ")
			self._glos.setInfo("copyright", " ".join(words[1:]))
			pos = words.index("Copyright")
			try:
				year = int(words[pos + 1])
			except ValueError:
				log.warning(f"unexpected line: {copyrightLine}")
			else:
				self._glos.setInfo("creationTime", f"{year}-01-01")

		self.wordnet = WordNet(
			filename,
			gram_color=self._gram_color,
			word_title=self._word_title,
		)
		log.info("Running wordnet.prepare()")
		self.wordnet.prepare()

		# TODO: metadata

	def close(self) -> None:
		self.wordnet = None

	def __iter__(self) -> Iterator[EntryType]:
		if self.wordnet is None:
			raise ValueError("self.wordnet is None")
		glos = self._glos
		for word, defi in self.wordnet.process():
			yield glos.newEntry(word, defi)
