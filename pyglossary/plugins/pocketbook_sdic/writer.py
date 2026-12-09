"""
Write PocketBook ``.sdic`` dictionary files.

Packages sorted glossary entries into PocketBook SDIC format for e-ink devices.
"""

from __future__ import annotations

import json
import os
import re
import struct
import zlib
from typing import TYPE_CHECKING

from pyglossary.core import log

if TYPE_CHECKING:
	from collections.abc import Generator

	from pyglossary.stubs.glossary_types import EntryType, WriterGlossaryType

__all__ = [
	"BLOCK_TRAILER",
	"BODY_PREFIX",
	"BODY_SUFFIX",
	"DEFAULT_MAX_ENTRY_SIZE",
	"FORMAT_VERSION",
	"HEADER_SIZE",
	"MAX_COMPRESSED_BLOCK_SIZE",
	"MAX_RAW_BLOCK_SIZE",
	"MAX_WORDS_PER_BLOCK",
	"SIGNATURE",
	"Writer",
	"_build_header",
	"_build_sparse_index",
	"_encode_entry",
	"_pack_blocks",
	"_prepare_collate_section",
	"_prepare_keyboard_section",
	"_prepare_metadata_section",
	"_prepare_morphems_section",
	"_prepare_section_compressed",
	"_prepare_sparse_index_section",
	"encode_body",
	"get_collated_key",
	"load_collates",
]


# SDIC format constants
SIGNATURE = b"SDIC"
FORMAT_VERSION = 0x101
HEADER_SIZE = 128
MAX_NAME_SIZE = 64
DEFAULT_MAX_ENTRY_SIZE = 0xFFFC  # 65532

# Block packing limits
MAX_WORDS_PER_BLOCK = 100
MAX_RAW_BLOCK_SIZE = 65531
MAX_COMPRESSED_BLOCK_SIZE = 4097

# Entry body markers
BODY_PREFIX = b"\x20"
BODY_SUFFIX = b"\x20\x0a\x00"
BLOCK_TRAILER = b"\x00\x00"

# Mapping of codepoint -> replacement codepoint, or None to delete the character.
# Compatible with str.translate().
CollateTable = dict[int, int | None]


def load_collates(path: str) -> CollateTable:
	"""
	Parse collates.txt into a mapping of codepoint -> canonical codepoint.

	Each line has the form ``chars=C`` where every character before the
	last ``=`` maps to the first character after ``=``.  An empty
	right-hand side means *strip* (map to 0).
	"""
	collate: CollateTable = {}
	with open(path, encoding="utf-8") as f:
		for raw_line in f:
			line = raw_line.rstrip("\r\n")
			if not line:
				continue
			eq_idx = line.rfind("=")
			if eq_idx < 0:
				continue
			right = line[eq_idx + 1 :]
			canonical: int | None = ord(right[0]) if right else None
			for ch in line[:eq_idx]:
				collate[ord(ch)] = canonical
	return collate


def get_collated_key(term: str, collate: CollateTable) -> str:
	"""Return the collated, uppercased form of *term*."""
	return term.translate(collate).upper()


def encode_body(text: str) -> bytes:
	"""
	Encode a definition body for SDIC.

	Strips leading whitespace from each line, removes literal newlines,
	removes class attributes from HTML tags,
	and preserves HTML tags and entities verbatim.
	"""
	parts = [line.lstrip(" \t") for line in text.split("\n")]
	text = "".join(parts)
	text = re.sub(r' class="[^"]*"', "", text)
	return text.encode("utf-8")


def _encode_entry(term: str, body_bytes: bytes) -> bytes:
	r"""
	Encode a single SDIC entry payload.

	Returns: [uint16 total_size][term\\0][0x20][body][0x20 0x0A 0x00]
	"""
	key = term.encode("utf-8") + b"\x00"
	payload = key + BODY_PREFIX + body_bytes + BODY_SUFFIX
	total_size = 2 + len(payload)
	return struct.pack("<H", total_size) + payload


def _pack_blocks(
	payloads: list[bytes],
) -> tuple[list[bytes], list[int], int, int]:
	"""
	Pack entry payloads into compressed blocks using binary search.

	Returns (blocks, counts, max_block_size, widened_count).
	"""
	total = len(payloads)
	blocks: list[bytes] = []
	counts: list[int] = []
	max_block_size = 0
	widened_count = 0

	start = 0
	while start < total:
		lo = 1
		hi = min(MAX_WORDS_PER_BLOCK, total - start)
		best_block: bytes | None = None
		best_count = 0

		while lo <= hi:
			mid = (lo + hi) // 2

			raw = b"".join(payloads[start : start + mid]) + BLOCK_TRAILER
			if len(raw) >= MAX_RAW_BLOCK_SIZE:
				hi = mid - 1
				continue

			blob = zlib.compress(raw, 9)
			if len(blob) < MAX_COMPRESSED_BLOCK_SIZE:
				best_block = blob
				best_count = mid
				lo = mid + 1
			else:
				hi = mid - 1

		if best_block is None:
			# Single-entry fallback with relaxed ceiling
			raw = payloads[start] + BLOCK_TRAILER
			blob = zlib.compress(raw, 9)
			if len(blob) > 0xFFFF:
				raise ValueError(
					f"entry at index {start} is too large: "
					f"{len(payloads[start])} bytes raw, "
					f"compresses to {len(blob)} bytes "
					f"(block limit: 65535)",
				)
			best_block = blob
			best_count = 1
			widened_count += 1

		max_block_size = max(max_block_size, len(best_block))

		blocks.append(best_block)
		counts.append(best_count)
		start += best_count

	return blocks, counts, max_block_size, widened_count


def _build_sparse_index(
	terms: list[str],
	blocks: list[bytes],
	counts: list[int],
) -> bytes:
	r"""Build the raw sparse index: [uint16 size][first_term\\0] per block."""
	buf = bytearray()
	entry_start = 0
	for block, count in zip(blocks, counts, strict=True):
		buf += struct.pack("<H", len(block))
		buf += terms[entry_start].encode("utf-8")
		buf += b"\x00"
		entry_start += count
	return bytes(buf)


def _prepare_section_compressed(data: bytes) -> bytes:
	"""Wrap *data* in a compressed section: [uint32 size][zlib data]."""
	size_prefix = struct.pack("<I", len(data))
	return size_prefix + zlib.compress(data, 9)


def _prepare_collate_section(collate: CollateTable) -> bytes:
	"""Build the collate section: [uint32 byte-length][pairs...]."""
	pairs = sorted(collate.items())
	body = bytearray()
	for k, v in pairs:
		body += struct.pack("<HH", k, v if v is not None else 0)
	return struct.pack("<I", len(body)) + bytes(body)


def _prepare_morphems_section(
	morphems: str,
	collate: CollateTable,
) -> bytes:
	"""Build the morphems section (UTF-16LE, zlib-compressed)."""
	body = bytearray()
	for raw_line in morphems.split("\n"):
		line = raw_line.strip()
		if not line or line.startswith(";"):
			continue
		processed = get_collated_key(line, collate)
		body += processed.encode("utf-16-le")
		body += b"\x00\x00"  # NUL terminator
	body += b"\x00\x00"  # final sentinel

	return _prepare_section_compressed(bytes(body))


def _prepare_keyboard_section(keyboard: str) -> bytes:
	"""Build the keyboard section (UTF-8, zlib-compressed)."""
	if len(keyboard) >= 4096:
		raise ValueError("keyboard file is too large (>= 4096 bytes)")
	return _prepare_section_compressed(keyboard.encode("utf-8"))


def _prepare_metadata_section(meta: str) -> bytes:
	"""
	Build the optional JSON metadata section: [uint32 size][json bytes].

	Ensures all nine keys required by libdictionary.so are present.
	"""
	data = json.loads(meta)
	full_meta = {
		"version": int(data.get("version") or 0),
		"specialProject": int(data.get("specialProject") or 0),
		"name": str(data.get("name") or ""),
		"localeFrom": str(data.get("localeFrom") or ""),
		"localeTo": str(data.get("localeTo") or ""),
		"description": str(data.get("description") or ""),
		"category": str(data.get("category") or ""),
		"provider": str(data.get("provider") or ""),
		"set": str(data.get("set") or ""),
	}

	json_bytes = json.dumps(full_meta, indent=2, ensure_ascii=False).encode("utf-8")
	return struct.pack("<I", len(json_bytes)) + json_bytes


def _prepare_sparse_index_section(sparse_index: bytes) -> bytes:
	"""
	Build the sparse index section (zlib-compressed).

	The uncompressed size includes the 2-byte trailer.
	"""
	uncompressed_size = len(sparse_index) + 2
	size_prefix = struct.pack("<I", uncompressed_size)
	return size_prefix + zlib.compress(sparse_index + b"\x00\x00", 9)


def _build_header(
	entry_count: int,
	max_entry_size: int,
	name: str,
	section_sizes: list[int],
	metadata_len: int = 0,
) -> bytes:
	"""Build the 128-byte SDIC header."""
	header = bytearray(HEADER_SIZE)
	# Signature (0x00)
	header[0x00:0x04] = SIGNATURE
	# Version (0x04)
	struct.pack_into("<I", header, 0x04, FORMAT_VERSION)
	# EntryCount (0x08)
	struct.pack_into("<I", header, 0x08, entry_count)
	# MaxEntrySize (0x0C)
	struct.pack_into("<I", header, 0x0C, max(DEFAULT_MAX_ENTRY_SIZE, max_entry_size))
	# Reserved1 (0x10-0x1B) stays zero — padding
	# EncryptionSeed (0x1C) stays zero

	# Section offsets
	offset = HEADER_SIZE
	if metadata_len > 0:
		# MetadataOffset (0x20)
		struct.pack_into("<I", header, 0x20, offset)
		offset += metadata_len
	# CollateOffset (0x24)
	struct.pack_into("<I", header, 0x24, offset)
	offset += section_sizes[0]
	# MorphemsOffset (0x28)
	struct.pack_into("<I", header, 0x28, offset)
	offset += section_sizes[1]
	# KeyboardOffset (0x2C)
	struct.pack_into("<I", header, 0x2C, offset)
	offset += section_sizes[2]
	# Reserved2 (0x30-0x37) stays zero — no DRM
	# SparseIndexOffset (0x38)
	struct.pack_into("<I", header, 0x38, offset)
	offset += section_sizes[3]
	# FirstDataBlockOffset (0x3C)
	struct.pack_into("<I", header, 0x3C, offset)

	# Name (0x40, 64 bytes, null-padded)
	name_bytes = name.encode("utf-8")[:MAX_NAME_SIZE]
	header[0x40 : 0x40 + len(name_bytes)] = name_bytes

	return bytes(header)


def _resolve_metadata_file(
	explicit_path: str | None,
	metadata_dir: str | None,
	filename: str,
	defaults_dir: str | None,
) -> str | None:
	"""Resolve a metadata file path using the fallback chain."""
	if explicit_path:
		if not os.path.isfile(explicit_path):
			raise FileNotFoundError(
				f"Explicit metadata file not found: {explicit_path}",
			)
		return explicit_path
	if metadata_dir:
		path = os.path.join(metadata_dir, filename)
		if os.path.isfile(path):
			return path
		if defaults_dir is None:
			return None
		raise FileNotFoundError(
			f"{filename} not found in metadata_dir: {metadata_dir}",
		)
	if defaults_dir is None:
		return None
	return os.path.join(defaults_dir, filename)


def _collect_entries(
	entries: list[tuple[str, str]],
) -> Generator[None, EntryType, None]:
	"""Consume glossary entries, appending (term, definition) pairs."""
	data_count = 0
	while True:
		entry = yield
		if entry is None:
			break
		if entry.isData():
			data_count += 1
			continue
		term = entry.l_term[0] if entry.l_term else entry.s_term
		entries.append((term, entry.defi))

	if data_count > 0:
		log.warning(
			f"Skipped {data_count} binary resource"
			f" entr{'ies' if data_count != 1 else 'y'}"
			f" (not supported by SDIC format)",
		)


def _sort_entries(
	entries: list[tuple[str, str]],
	collate: CollateTable,
) -> list[tuple[str, str]]:
	"""Sort entries by collated key, then raw term for determinism."""
	return sorted(
		entries,
		key=lambda e: (get_collated_key(e[0], collate), e[0]),
	)


def _merge_entries(
	entries: list[tuple[str, str]],
	separator: str,
) -> list[tuple[str, str]]:
	"""Merge duplicate headwords using *separator*."""
	if not entries:
		return entries

	merged: list[tuple[str, str]] = [entries[0]]
	for term, defi in entries[1:]:
		if term == merged[-1][0]:
			merged[-1] = (term, merged[-1][1] + separator + defi)
		else:
			merged.append((term, defi))

	if len(entries) != len(merged):
		log.info(f"SDIC: merged {len(entries) - len(merged)} duplicate headwords")
	return merged


def _encode_entries(
	entries: list[tuple[str, str]],
) -> tuple[list[str], list[bytes], int]:
	"""Encode entries, returning terms, payloads and the largest payload size."""
	terms: list[str] = []
	payloads: list[bytes] = []
	max_entry_size = 0
	for term, defi in entries:
		body_bytes = encode_body(defi)
		try:
			payload = _encode_entry(term, body_bytes)
		except struct.error:
			# 'H' format requires 0 <= number <= 65535
			log.warning(
				f"SDIC: cannot encode entry for term {term!r}"
				f", body length: {len(body_bytes)}"
			)
			continue
		max_entry_size = max(max_entry_size, len(payload))
		terms.append(term)
		payloads.append(payload)

	return terms, payloads, max_entry_size


def _build_sections(
	collate: CollateTable,
	morphems: str,
	keyboard: str,
	sparse_index_raw: bytes,
) -> tuple[bytes, bytes, bytes, bytes]:
	"""Build collate, morphems, keyboard and sparse-index sections."""
	return (
		_prepare_collate_section(collate),
		_prepare_morphems_section(morphems, collate),
		_prepare_keyboard_section(keyboard),
		_prepare_sparse_index_section(sparse_index_raw),
	)


def _write_sdic_file(
	filename: str,
	header: bytes,
	metadata_section: bytes,
	sections: tuple[bytes, ...],
	blocks: list[bytes],
) -> None:
	"""Write the assembled SDIC file."""
	with open(filename, "wb") as f:
		f.write(header)
		if metadata_section:
			f.write(metadata_section)
		f.writelines(sections)
		f.writelines(blocks)


class Writer:
	"""Write glossary files in Pocketbook Sdic format."""

	defiFormats = {
		"m": "m",
		"h": "h",
		"x": "x",
		"b": "",  # dropped
	}

	_metadata_dir: str = ""
	_collates_path: str = ""
	_keyboard_path: str = ""
	_morphems_path: str = ""
	_metadata_json_path: str = ""
	_merge_separator: str = "<br>"

	def __init__(self, glos: WriterGlossaryType) -> None:
		self._glos = glos
		self._filename = ""

	def open(self, filename: str) -> None:
		self._filename = filename

	def finish(self) -> None:
		self._filename = ""

	def _load_config(self) -> tuple[CollateTable, str, str, bytes]:
		"""Resolve and load collate, morphems, keyboard and metadata sources."""
		defaults_dir = os.path.join(
			os.path.dirname(__file__),
			"defaults",
		)
		metadata_dir = self._metadata_dir or None

		collates_path = _resolve_metadata_file(
			self._collates_path or None,
			metadata_dir,
			"collates.txt",
			defaults_dir,
		)
		morphems_path = _resolve_metadata_file(
			self._morphems_path or None,
			metadata_dir,
			"morphems.txt",
			defaults_dir,
		)
		keyboard_path = _resolve_metadata_file(
			self._keyboard_path or None,
			metadata_dir,
			"keyboard.txt",
			defaults_dir,
		)
		metadata_json_path = _resolve_metadata_file(
			self._metadata_json_path or None,
			metadata_dir,
			"metadata.json",
			None,
		)

		assert collates_path is not None
		assert morphems_path is not None
		assert keyboard_path is not None
		collate = load_collates(collates_path)
		with open(morphems_path, encoding="utf-8") as f:
			morphems = f.read().strip()
		with open(keyboard_path, encoding="utf-8") as f:
			keyboard = f.read().strip()

		metadata_section = b""
		if metadata_json_path:
			with open(metadata_json_path, encoding="utf-8") as f:
				metadata_section = _prepare_metadata_section(f.read())

		return collate, morphems, keyboard, metadata_section

	def write(self) -> Generator[None, EntryType, None]:
		collate, morphems, keyboard, metadata_section = self._load_config()

		entries: list[tuple[str, str]] = []
		yield from _collect_entries(entries)
		if not entries:
			log.warning("No entries to write")
			return

		entries = _sort_entries(entries, collate)
		entries = _merge_entries(entries, self._merge_separator)
		terms, payloads, max_entry_size = _encode_entries(entries)

		blocks, counts, _max_block_size, widened_count = _pack_blocks(payloads)
		if widened_count > 0:
			log.info(
				f"SDIC: {widened_count} block(s) exceeded default compressed size limit",
			)

		sparse_index_raw = _build_sparse_index(terms, blocks, counts)
		sections = _build_sections(
			collate,
			morphems,
			keyboard,
			sparse_index_raw,
		)

		name = (
			self._glos.getInfo("bookname")
			or self._glos.getInfo("name")
			or self._glos.getInfo("description")
			or "Dictionary"
		)
		header = _build_header(
			entry_count=len(entries),
			max_entry_size=max_entry_size,
			name=name,
			section_sizes=[len(section) for section in sections],
			metadata_len=len(metadata_section),
		)

		_write_sdic_file(
			self._filename,
			header,
			metadata_section,
			sections,
			blocks,
		)

		log.info(
			f"SDIC: wrote {len(entries)} entries"
			f" in {len(blocks)} blocks to {self._filename}",
		)
