"""
Read EDICT2 Japanese-English dictionary text files.

Parses EDICT2/JMdict-style lines with kanji, reading, and sense fields. Splits
multi-sense entries and converts markup into glossary definitions with optional
pitch-accent and romanization helpers from sibling modules.
"""

from __future__ import annotations

# mypy: ignore-errors
from typing import TYPE_CHECKING

from pyglossary.core import log
from pyglossary.utils.io_utils import nullTextIO

from .conv import (
	Article,
	create_render_definition,
	parse_line_simp,
	parse_line_trad,
	render_article,
	render_syllables_color,
	render_syllables_no_color,
)

if TYPE_CHECKING:
	import io
	from collections.abc import Iterator

	from pyglossary.stubs.glossary_types import EntryType, ReaderGlossaryType

__all__ = ["Reader"]


class Reader:
	"""Read EDICT2 glossary files."""

	defiFormats = ["h"]

	useByteProgress = True
	depends = {
		"lxml": "lxml",
	}

	_encoding: str = "utf-8"
	_traditional_title: bool = False
	_colorize_tones: bool = True
	_link_references: bool = False
	_summary_alternatives: bool = False

	def __init__(self, glos: ReaderGlossaryType) -> None:
		self._glos = glos
		self.file: io.TextIOBase = nullTextIO
		self._fileSize = 0

	def open(self, filename: str) -> None:
		# self._glos.sourceLangName = "Chinese"
		# self._glos.targetLangName = "English"

		cfile = self.file = open(filename, encoding=self._encoding)

		if cfile.seekable():
			cfile.seek(0, 2)
			self._fileSize = cfile.tell()
			cfile.seek(0)
			# self._glos.setInfo("input_file_size", f"{self._fileSize}")
		else:
			log.warning("EDICT2 Reader: file is not seekable")

	def close(self) -> None:
		self.file.close()
		self.file = nullTextIO

	def countResourceFiles(self) -> int:
		return 0

	def __len__(self) -> int:
		return 0

	def __iter__(self) -> Iterator[EntryType]:
		file = self.file
		fileSize = self._fileSize
		glos = self._glos

		render_syllables = (
			render_syllables_color if self._colorize_tones else render_syllables_no_color
		)
		parse_line = parse_line_trad if self._traditional_title else parse_line_simp
		render_definition = create_render_definition(
			traditional_title=self._traditional_title,
			link_references=self._link_references,
		)

		while True:
			line = file.readline()
			if not line:
				break
			line = line.rstrip("\n")
			if not line:
				continue
			if line.startswith("#"):
				continue
			parts = parse_line(line)
			if parts is None:
				log.warning(f"bad line: {line!r}")
				continue
			article = Article(*parts)
			names, article_text = render_article(
				render_syllables,
				render_definition,
				article,
			)
			if self._summary_alternatives:
				names += [article.pinyin]
				names += article.definition_summaries()
			yield glos.newEntry(
				names,
				article_text,
				defiFormat="h",
				byteProgress=(file.tell(), fileSize) if fileSize else None,
			)
