"""
Read Wiktionary data extracted by Wiktextract (JSON/JSONL).

Maps Wiktextract lemma objects to glossary entries, rendering senses, tags,
etymology, and pronunciations as HTML. Handles multilingual Wiktionary dumps
processed through the Wiktextract tool chain.
"""

from __future__ import annotations

# mypy: ignore-errors
import collections
from io import BytesIO
from json import loads as json_loads
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
	from collections import Counter
	from collections.abc import Callable, Iterator
	from io import IOBase
	from typing import Any

	from pyglossary.stubs.glossary_types import EntryType, ReaderGlossaryType
	from pyglossary.stubs.lxml_types import T_htmlfile


from pyglossary.compress import (
	compressionOpen,
	stdCompressions,
)
from pyglossary.core import exc_note, log, pip
from pyglossary.utils.io_utils import nullBinaryIO

__all__ = ["Reader"]


class Reader:
	"""Read Wiktextract glossary files."""

	defiFormats = ["h"]

	useByteProgress = True
	compressions = stdCompressions
	depends = {
		"lxml": "lxml",
	}

	_word_title: bool = False
	_gram_color: str = "green"

	# 'top right' or 'top right bottom left'
	_example_padding: str = "10px 20px"

	_audio: bool = True

	_audio_formats: list[str] = ["ogg", "mp3"]

	_categories: bool = False

	topicStyle = (
		"color:white;"
		"background:green;"
		"padding-left:3px;"
		"padding-right:3px;"
		"border-radius:0.5ex;"
		# 0.5ex ~= 0.3em, but "ex" is recommended
	)

	def __init__(self, glos: ReaderGlossaryType) -> None:
		self._glos = glos
		self._filename = ""
		self._file: IOBase = nullBinaryIO
		self._fileSize = 0
		self._entryCount = 0
		self._badExampleKeys = {
			"bold_literal_offsets",
			"bold_text_offsets",
			"bold_translation_offsets",
		}

	def open(
		self,
		filename: str,
	) -> None:
		try:
			pass
		except ModuleNotFoundError as e:
			exc_note(e, f"Run `{pip} install lxml` to install")
			raise

		self._filename = filename
		cfile = compressionOpen(filename, mode="rt", encoding="utf-8")

		if cfile.seekable():
			cfile.seek(0, 2)
			self._fileSize = cfile.tell()
			cfile.seek(0)
			self._glos.setInfo("input_file_size", str(self._fileSize))
		else:
			self.warning("Wiktextract Reader: file is not seekable")

		self._glos.setDefaultDefiFormat("h")

		if self._word_title:
			self._glos.setInfo("definition_has_headwords", "True")

		self._file = cfile
		self._warnings: Counter[str] = collections.Counter()

	def close(self) -> None:
		self._file.close()
		self._file = nullBinaryIO
		self._filename = ""
		self._fileSize = 0

	def countResourceFiles(self) -> int:
		return 0

	def __len__(self) -> int:
		return 0

	def __iter__(self) -> Iterator[EntryType]:
		while line := self._file.readline():
			line = line.strip()
			if not line:
				continue
			yield self.makeEntry(json_loads(line))
		for msg_, count in self._warnings.most_common():
			msg = msg_
			if count > 1:
				msg = f"[{count} times] {msg}"
			log.warning(msg)

	def warning(self, msg: str) -> None:
		self._warnings[msg] += 1

	def _makeKeywords(self, data: dict[str, Any]) -> list[str]:
		keywords: list[str] = []
		inflectedKeywords: list[str] = []

		term = data.get("word")
		if term:
			keywords.append(term)

		for formDict in data.get("forms", []):
			form: str = formDict.get("form", "")
			if not form:
				continue
			if len(form) > 80:
				self.warning(f"'form' too long: {form}")
				continue
			source: str = formDict.get("source", "")
			# tags = formDict.get("tags", [])
			if source == "Inflection":
				inflectedKeywords.append(form)
			else:
				keywords.append(form)

		return keywords + inflectedKeywords

	@staticmethod
	def _preprocessEntry(data: dict[str, Any]) -> dict[str, Any]:
		# Check if the entry is need preprocessing
		lang = data.get("lang")
		langCode = data.get("lang_code")
		if lang == "Chinese" or langCode == "zh":
			from .zh_utils import processChinese

			data = processChinese(data)
		return data

	def _writeKeywordsTitle(
		self,
		hf: T_htmlfile,
		keywords: list[str],
	) -> None:
		from lxml import etree as ET

		for keyword in keywords:
			titleTag = self._glos.titleTag(keyword)
			if titleTag:
				with hf.element(titleTag):
					hf.write(keyword)
			else:
				hf.write(keyword)
			hf.write(ET.Element("br"))

	def _writeSounds(  # noqa: PLR6301
		self,
		hf: T_htmlfile,
		data: dict[str, Any],
	) -> None:
		lang = data.get("lang")
		langCode = data.get("lang_code")
		# TODO: change this
		if lang == "Chinese" or langCode == "zh":
			self.writeSoundsChinese(hf, data.get("sounds"))
		else:
			self.writeSoundList(hf, data.get("sounds"))

	def _writePos(
		self,
		hf: T_htmlfile,
		data: dict[str, Any],
	) -> None:
		pos: str | None = data.get("pos")
		if not pos:
			return
		with hf.element("div", attrib={"class": "pos"}):
			with hf.element("font", color=self._gram_color):
				hf.write(pos)

	def _writeEtymology(  # noqa: PLR6301
		self,
		hf: T_htmlfile,
		data: dict[str, Any],
	) -> None:
		from lxml import etree as ET

		etymology: str = data.get("etymology_text", "")
		if not etymology:
			return
		hf.write(ET.Element("br"))
		with hf.element("div"):
			hf.write(f"Etymology: {etymology}")

	@staticmethod
	def _collectCategories(
		senses: list[dict[str, Any]],
	) -> list[dict[str, Any]]:
		categories = []
		for sense in senses:
			senseCats = sense.get("categories")
			if senseCats:
				categories += senseCats
		return categories

	def makeEntry(self, data: dict[str, Any]) -> EntryType:
		from lxml import etree as ET

		f = BytesIO()
		keywords = self._makeKeywords(data)
		data = self._preprocessEntry(data)

		with ET.htmlfile(f, encoding="utf-8") as hf:
			with hf.element("div"):
				if self._word_title:
					self._writeKeywordsTitle(hf, keywords)

				hf_ = cast("T_htmlfile", hf)

				self._writeSounds(hf_, data)

				self._writePos(hf_, data)

				senses = data.get("senses") or []

				self.writeSenseList(hf_, senses)  # type: ignore

				self.writeSynonyms(hf_, data.get("synonyms"))  # type: ignore

				self.writeAntonyms(hf_, data.get("antonyms"))  # type: ignore

				# TODO: data.get("translations")
				# list[dict[str, str]]
				# dict keys: code, "lang", "sense", "word"

				self._writeEtymology(hf_, data)

				if self._categories:
					self.writeSenseCategories(
						hf_,
						self._collectCategories(senses),
					)

		defi = f.getvalue().decode("utf-8")
		# defi = defi.replace("\xa0", "&nbsp;")  # do we need to do this?
		file = self._file
		return self._glos.newEntry(
			keywords,
			defi,
			defiFormat="h",
			byteProgress=(file.tell(), self._fileSize),
		)

	# "homophone" key found in Dutch and Arabic dictionaries
	# (similar-sounding words for Arabic)
	# rhymes are links on Wiktionary website, for example:
	# <a href="/wiki/Rhymes:English/u%CB%90b" title="Rhymes:English/uːb">
	pronTypes = {
		"ipa": "IPA",
		"other": "Other",
		"rhymes": "Rhymes",
		"homophone": "Homophone",
	}

	def writeSoundListPron(
		self,
		hf: T_htmlfile,
		soundList: list[dict[str, Any]],
	) -> None:
		def writeSound(sound: dict[str, Any]) -> None:
			for pronType, className in self.pronTypes.items():
				text = sound.get(pronType)
				if not text:
					continue
				with hf.element("li"):
					tags = sound.get("tags")
					note = sound.get("note")
					if tags:
						with hf.element("small"):
							hf.write("(" + ", ".join(tags) + ") ")
					elif note:
						with hf.element("small"):
							hf.write("(" + note + ") ")
					hf.write(className + ": ")
					with hf.element(
						"span",
						attrib={
							"class": className,
						},
					):
						hf.write(str(text))

		with hf.element("div", attrib={"class": "pronunciations"}):
			# with hf.element("b"):
			hf.write("Pronunciation:")
			with hf.element("ul"):
				for sound in soundList:
					writeSound(sound)

	def writeSoundAudio(
		self,
		hf: T_htmlfile,
		sound: dict[str, Any],
	) -> None:
		# TODO: add a read-option for audio
		# keys for audio:
		# "audio" (file name), "text" (link text), "ogg_url", "mp3_url"
		# possible "tags" (list[str])

		text = sound.get("text")
		if text:
			hf.write(f"{text}: ")
		with hf.element("audio", attrib={"controls": ""}):
			for format_ in self._audio_formats:
				url = sound.get(f"{format_}_url")
				if not url:
					continue
				with hf.element(
					"source",
					attrib={
						"src": url,
						"type": f"audio/{format_}",
					},
				):
					pass

	def writeSoundsChinese(  # noqa: PLR6301
		self,
		hf: T_htmlfile,
		soundList: dict[str, Any] | None,
	) -> None:
		if not soundList:
			return

		def writePhonDialect(hf: T_htmlfile, dialect: dict[str, Any]) -> None:
			with hf.element("ul"):
				for phonSystem, text in dialect.items():
					# TODO: user uppercase/capitalized phonSystem for className
					className = f"pron {phonSystem}" if phonSystem else "pron"
					with hf.element("li"):
						if phonSystem:
							with hf.element("small"):
								hf.write("(" + phonSystem + "): ")
						with hf.element(
							"span",
							attrib={
								"class": className,
							},
						):
							hf.write(str(", ".join(text)))

		with hf.element("div", attrib={"class": "pronunciations"}):
			for lang in soundList:
				with hf.element("ul"), hf.element("li"):
					hf.write(f"{lang}: ")
					for dialect in soundList[lang]:
						if not dialect:
							writePhonDialect(hf, soundList[lang][dialect])
							continue
						with hf.element("ul"), hf.element("li"):
							hf.write(dialect)
							writePhonDialect(hf, soundList[lang][dialect])

	def writeSoundList(
		self,
		hf: T_htmlfile,
		soundList: list[dict[str, Any]] | None,
	) -> None:
		if not soundList:
			return

		pronList: list[dict[str, Any]] = []
		audioList: list[dict[str, Any]] = []

		for sound in soundList:
			if "audio" in sound:
				if self._audio:
					audioList.append(sound)
				continue
			pronList.append(sound)
			# can it contain both audio and pronunciation?

		if pronList:
			self.writeSoundListPron(hf, pronList)

		for sound in audioList:
			with hf.element("div", attrib={"class": "audio"}):
				self.writeSoundAudio(hf, sound)

	def writeSenseList(
		self,
		hf: T_htmlfile,
		senseList: list[dict[str, Any]],
	) -> None:
		if not senseList:
			return

		self.makeList(
			hf,
			senseList,
			self.writeSense,
		)

	def writeSenseGloss(  # noqa: PLR6301
		self,
		hf: T_htmlfile,
		text: str | None,
	) -> None:
		hf.write(text or "")

	def writeSenseCategory(  # noqa: PLR6301
		self,
		hf: T_htmlfile,
		category: dict[str, Any],
	) -> None:
		# keys: name: str, kind: str, parents: list, source: str
		# values for "source" (that I found): "w", "w+disamb"
		name = category.get("name")
		if not name:
			self.warning(f"{category = }")
			return
		desc = name
		source = category.get("source")
		if source:
			desc = f"{desc} (source: {source})"
		hf.write(desc)

	def writeSenseCategories(
		self,
		hf: T_htmlfile,
		categories: list[dict[str, Any]] | None,
	) -> None:
		if not categories:
			return
		# long names, mostly about grammar?
		with hf.element("div", attrib={"class": "categories"}):
			hf.write("Categories: ")
			self.makeList(hf, categories, self.writeSenseCategory)

	def _applyRuby(self, example: dict[str, str | list]) -> None:  # noqa: PLR6301
		# Implement rudimentary ruby text handler by simply put them in "()"
		# TODO: implement correctly formatted ruby text (i.e., as small script on top)
		textValue: str = example.get("text", "")
		ruby = example.pop("ruby", None)
		if not textValue or not ruby:
			return
		# Wiktextract lists readings in text order. A repeated character
		# can have a different reading at each occurrence.
		parts = []
		start = 0
		for word, phon in ruby:
			if not word:
				continue
			index = textValue.find(word, start)
			if index < 0:
				# Alignment is lost; stop rather than applying later
				# readings to earlier occurrences.
				break
			end = index + len(word)
			parts.append(textValue[start:end])
			parts.append(f"({phon})")
			start = end
		parts.append(textValue[start:])
		example["text"] = "".join(parts)

	def _addExampleItems(
		self,
		textList: list[tuple[str | None, str]],
		key: str,
		prefix: str | None,
		value: list,
	) -> None:
		if key in self._badExampleKeys:
			return
		for item in value:
			if isinstance(item, str):
				textList.append((prefix, item))
				continue
			if isinstance(item, list):
				self._addExampleItems(textList, key, prefix, item)
				continue

			log.warning(f"writeSenseExample: bad item {item=} in {key=}")
			self._badExampleKeys.add(key)
			return

	def _addExampleValue(
		self,
		textList: list[tuple[str | None, str]],
		key: str,
		value: str | list,
	) -> None:
		if not value:
			return

		prefix: str | None = key
		if prefix in ("text",):  # noqa: PLR6201, FURB171
			prefix = None
		if isinstance(value, str):
			textList.append((prefix, value))
		elif isinstance(value, list):
			self._addExampleItems(textList, key, prefix, value)
		else:
			log.error(f"writeSenseExample: invalid type for {value=}")

	def _getExampleTextList(
		self,
		example: dict[str, str | list],
	) -> list[tuple[str | None, str]]:
		# example keys: text, "english", "ref", "type"

		example.pop("ref", "")
		example.pop("type", "")
		example.pop("bold_text_offsets", "")
		example.pop("bold_roman_offsets", "")
		example.pop("bold_translation_offsets", "")

		textList: list[tuple[str | None, str]] = []
		exampleValue: str | list = example.pop("example", "")
		if exampleValue:
			assert isinstance(exampleValue, str), f"{exampleValue=}"
			textList.append((None, exampleValue))
		hasRuby = bool(example.get("ruby"))
		self._applyRuby(example)
		if hasRuby:
			# A translation may precede the annotated text in the source.
			for key in ("text", "roman"):
				self._addExampleValue(textList, key, example.pop(key, ""))

		for key, value in example.items():
			self._addExampleValue(textList, key, value)

		return textList

	@staticmethod
	def _writeExamplePair(
		hf: T_htmlfile,
		prefix: str | None,
		text: str,
	) -> None:
		if prefix:
			with hf.element("b"):
				hf.write(prefix)
			hf.write(": ")
		hf.write(text)

	def writeSenseExample(  # noqa: PLR6301
		self,
		hf: T_htmlfile,
		example: dict[str, str | list],
	) -> None:
		textList = self._getExampleTextList(example)
		if not textList:
			return

		if len(textList) == 1:
			prefix, text = textList[0]
			self._writeExamplePair(hf, prefix, text)
			return

		with hf.element("ul"):
			for prefix, text in textList:
				with hf.element("li"):
					self._writeExamplePair(hf, prefix, text)

	def writeSenseExamples(
		self,
		hf: T_htmlfile,
		examples: list[dict[str, str | list]] | None,
	) -> None:
		from lxml import etree as ET

		if not examples:
			return
		hf.write(ET.Element("br"))
		with hf.element("div", attrib={"class": "examples"}):
			hf.write("Examples:")
			hf.write(ET.Element("br"))
			for example in examples:
				with hf.element(
					"div",
					attrib={
						"class": "example",
						"style": f"padding: {self._example_padding};",
					},
				):
					self.writeSenseExample(hf, example)

	def writeSenseFormOf(  # noqa: PLR6301
		self,
		hf: T_htmlfile,
		form_of: dict[str, str],
	) -> None:
		from lxml import etree as ET

		# {"word": ..., "extra": ...}
		term = form_of.get("word")
		if not term:
			return
		hf.write(term)
		extra = form_of.get("extra")
		if extra:
			hf.write(ET.Element("br"))
			hf.write(extra)

	def writeSenseFormOfList(
		self,
		hf: T_htmlfile,
		form_of_list: list[dict[str, str]] | None,
	) -> None:
		if not form_of_list:
			return
		with hf.element("div", attrib={"class": "form_of"}):
			hf.write("Form of: ")
			self.makeList(hf, form_of_list, self.writeSenseFormOf)

	def writeTags(
		self,
		hf: T_htmlfile,
		tags: list[str] | None,
		toRemove: list[str] | None,
	) -> None:
		if not tags:
			return

		if toRemove:
			for tag in toRemove:
				if tag in tags:
					tags.remove(tag)
		if not tags:
			return

		with hf.element("div", attrib={"class": "tags"}):
			for i, tag in enumerate(tags):
				if i > 0:
					hf.write(", ")
				with hf.element("font", color=self._gram_color):
					hf.write(tag)

	def writeTopics(
		self,
		hf: T_htmlfile,
		topics: list[str] | None,
	) -> None:
		if not topics:
			return

		with hf.element("div", attrib={"class": "tags"}):
			for i, topic in enumerate(topics):
				if i > 0:
					hf.write(" ")
				with hf.element("span", style=self.topicStyle):
					hf.write(topic)

	def addBwordLink(  # noqa: PLR6301
		self,
		hf: T_htmlfile,
		term: str,
		wordClass: str = "",
	) -> None:
		i = term.find(" [")
		if i >= 0:
			term = term[:i]
		if not term:
			return
		attrib = {"href": f"bword://{term}"}
		if wordClass:
			attrib["class"] = wordClass
		with hf.element(
			"a",
			attrib=attrib,
		):
			hf.write(term)

	def writeSynonyms(
		self,
		hf: T_htmlfile,
		synonyms: list[dict[str, Any]] | None,
	) -> None:
		if not synonyms:
			return

		#   "word": "str",
		#   "sense": "str",
		#   "_dis1": "str",
		#   "tags": list[str]
		#   "extra": "str",
		#   "english": "str"

		with hf.element("div"):
			hf.write("Synonyms: ")
			for i, item in enumerate(synonyms):
				if i > 0:
					hf.write(", ")
				term = item.get("word")
				if not term:
					continue
				self.addBwordLink(hf, term)

	def writeAntonyms(
		self,
		hf: T_htmlfile,
		antonyms: list[dict[str, str]] | None,
	) -> None:
		if not antonyms:
			return
		# dict keys: word
		with hf.element("div"):
			hf.write("Antonyms: ")
			for i, item in enumerate(antonyms):
				if i > 0:
					hf.write(", ")
				term = item.get("word")
				if not term:
					continue
				self.addBwordLink(hf, term, wordClass="antonym")

	def writeRelated(
		self,
		hf: T_htmlfile,
		relatedList: list[dict[str, str]] | None,
	) -> None:
		if not relatedList:
			return
		# dict keys: sense, "word", "english"
		with hf.element("div"):
			hf.write("Related: ")
			for i, item in enumerate(relatedList):
				if i > 0:
					hf.write(", ")
				term = item.get("word")
				if not term:
					continue
				self.addBwordLink(hf, term)

	def writeSenseLinks(
		self,
		hf: T_htmlfile,
		linkList: list[list[str]] | None,
	) -> None:
		if not linkList:
			return
		with hf.element("div"):
			hf.write("Links: ")
			for i, link in enumerate(linkList):
				if len(link) != 2:
					self.warning(f"unexpected {link =}")
					continue
				text, ref = link
				sq = ref.find("#")
				if sq == 0:
					ref = text
				elif sq > 0:
					ref = ref[:sq]
				if i > 0:
					hf.write(", ")
				self.addBwordLink(hf, ref)

	def writeSense(
		self,
		hf: T_htmlfile,
		sense: dict[str, Any],
	) -> None:
		from lxml import etree as ET

		# tags seem to be mostly about grammar, so with format it like grammar
		self.writeTags(
			hf,
			sense.get("tags"),
			toRemove=["form-of"],
		)

		# for key in ("english",):
		# 	text: "str | None" = sense.get("english")
		# 	if not text:
		# 		continue
		# 	keyCap = key.capitalize()
		# 	with hf.element("div"):
		# 		with hf.element("b"):
		# 			hf.write(keyCap)
		# 		hf.write(f": {text}")

		# sense["glosses"] and sense["english"] seems to be unreliable
		# for example:
		#   "raw_glosses": ["(short) story, fable, play"],
		#   "english": "short",
		#   "glosses": ["story, fable, play"],

		glosses: list[str] | None = sense.get("raw_glosses")
		if not glosses:
			glosses = sense.get("glosses")
		if glosses:
			self.makeList(hf, glosses, self.writeSenseGloss)

		self.writeTopics(hf, sense.get("topics"))

		self.writeSenseFormOfList(hf, sense.get("form_of"))

		self.writeSynonyms(hf, sense.get("synonyms"))

		self.writeAntonyms(hf, sense.get("antonyms"))

		self.writeRelated(hf, sense.get("related"))

		self.writeSenseLinks(hf, sense.get("links"))

		self.writeSenseExamples(hf, sense.get("examples"))

		# alt_of[i]["word"] seem to point to a word that is
		# mentioned in sense["raw_glosses"]
		# so we could try to find that word and turn it into a link
		# sense.get("alt_of"): list[dict[str, str]] | None

		# sense.get("wikipedia", []): list[str]
		# sense.get("wikidata", []): list[str]
		# sense.get("id", ""): str  # not useful
		# sense.get("senseid", []): list[str]  # not useful

		hf.write(ET.Element("br"))

	@staticmethod
	def makeList(  # noqa: PLR0913
		hf: T_htmlfile,
		input_objects: list[Any],
		processor: Callable,
		ordered: bool = True,
		skip_single: bool = True,
		# single_prefix: str = "",
		# list_type: str = "",
	) -> None:
		"""Wrap elements into <ol> if more than one element."""
		if not input_objects:
			return

		if skip_single and len(input_objects) == 1:
			# if single_prefix:
			# 	hf.write(single_prefix)
			processor(hf, input_objects[0])
			return

		attrib: dict[str, str] = {}
		# if list_type:
		# 	attrib["type"] = list_type

		with hf.element("ol" if ordered else "ul", attrib=attrib):
			for el in input_objects:
				with hf.element("li"):
					processor(hf, el)
