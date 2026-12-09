# -*- coding: utf-8 -*-
"""
MDict Writer - Ported from mdict-utils for PyGlossary
Creates MDX (dictionary) and MDD (data) files in the MDict format.

Original code from: https://github.com/zhansliu/writemdict
Adapted for PyGlossary by removing external dependencies.
"""

from __future__ import annotations

import datetime
import functools
import locale
import re
import string
import struct
import zlib
from typing import Any, BinaryIO, cast

from pyglossary.core import log
from pyglossary.plugin_lib.pureSalsa20 import Salsa20
from pyglossary.plugin_lib.ripemd128 import ripemd128

__all__ = ["MDictWriter", "ParameterError", "encrypt_key"]

HAVE_CRYPTO = True

try:
	# Optional LZO compression support
	import lzo

	HAVE_LZO = True
except ImportError:
	HAVE_LZO = False

# HTML escaping for headers
from html import escape

_REGEX_STRIP = re.compile(f"[{string.punctuation} ]+")


class ParameterError(Exception):
	"""Raised when some parameter to MdxWriter is invalid or uninterpretable."""


def _mdx_compress(data: bytes, compression_type: int = 2) -> bytes:
	"""Compress data using the specified MDX compression type."""
	# Handle LZO fallback - if LZO requested but not available, use zlib
	actual_compression_type = compression_type
	if compression_type == 1 and not HAVE_LZO:  # LZO requested but not available
		actual_compression_type = 2  # Fall back to zlib
		log.warning("LZO compression requested but not available, falling back to zlib")

	header = struct.pack(b"<L", actual_compression_type) + struct.pack(
		b">L", zlib.adler32(data) & 0xFFFFFFFF
	)

	if actual_compression_type == 0:  # no compression
		return header + data
	if actual_compression_type == 2:  # zlib
		return header + zlib.compress(
			data, level=6
		)  # balanced compression ratio (0=no, 9=max compression)
	if actual_compression_type == 1:  # lzo (should not reach here due to fallback above)
		if HAVE_LZO:
			compressed: bytes = lzo.compress(data)[5:]  # python-lzo adds a 5-byte header
			return header + compressed
		# This should not happen due to fallback above, but just in case
		return header + zlib.compress(data, level=6)
	raise ParameterError("Unknown compression type")


def _fast_encrypt(data: bytes, key: bytes) -> bytes:
	"""Fast encryption algorithm used in MDX."""
	b = bytearray(data)
	key_b = bytearray(key)
	previous = 0x36
	for i in range(len(b)):
		t = b[i] ^ previous ^ (i & 0xFF) ^ key_b[i % len(key_b)]
		previous = b[i] = ((t >> 4) | (t << 4)) & 0xFF
	return bytes(b)


def _mdx_encrypt(comp_block: bytes) -> bytes:
	"""Encrypt compressed MDX block."""
	if not HAVE_CRYPTO:
		return comp_block
	key = ripemd128(comp_block[4:8] + struct.pack(b"<L", 0x3695))
	return comp_block[0:8] + _fast_encrypt(comp_block[8:], key)


def _salsa_encrypt(plaintext: bytes, dict_key: bytes) -> bytes:
	"""Salsa20 encryption for MDX headers."""
	if not HAVE_CRYPTO:
		return plaintext
	assert isinstance(dict_key, bytes)
	assert isinstance(plaintext, bytes)
	encrypt_key = ripemd128(dict_key)
	s20 = Salsa20(key=encrypt_key, IV=b"\x00" * 8, rounds=8)
	return s20.encryptBytes(plaintext)


def _hexdump(bytes_blob: bytes) -> str:
	"""Returns a hexadecimal representation of bytes_blob."""
	return "".join(f"{c:02X}" for c in bytes_blob)


def encrypt_key(dict_key: bytes, **kwargs: str) -> str:
	"""Generates a hexadecimal key for use with the official MDict program."""
	if not HAVE_CRYPTO:
		raise NotImplementedError("Cryptographic functions not available")

	if ("email" not in kwargs and "device_id" not in kwargs) or (
		"email" in kwargs and "device_id" in kwargs
	):
		raise ParameterError(
			"Expected exactly one of email and device_id as keyword argument"
		)

	if "email" in kwargs:
		owner_info_digest = ripemd128(kwargs["email"].encode("ascii"))
	else:
		owner_info_digest = ripemd128(kwargs["device_id"].encode("ascii"))

	dict_key_digest = ripemd128(dict_key)

	s20 = Salsa20(key=owner_info_digest, IV=b"\x00" * 8, rounds=8)
	output_key = s20.encryptBytes(dict_key_digest)
	return _hexdump(output_key)


class _OffsetTableEntry:
	"""Represents one key/record pair in the MDX format."""

	def __init__(  # noqa: PLR0913
		self,
		key: bytes,
		key_null: bytes,
		key_len: int,
		offset: int,
		record_null: bytes | str,
		record_size: int | None = None,
		record_pos: int | None = None,
		encoding: str | None = None,
		is_mdd: bool | None = None,
	) -> None:
		self.key = key
		self.key_null = key_null
		self.key_len = key_len
		self.offset = offset
		self.record_null = record_null
		# Extended fields for compatibility
		self.record_size = record_size
		self.record_pos = record_pos
		self.encoding = encoding
		self.is_mdd = is_mdd

	def get_record_null(self) -> bytes:
		"""Get the record data, handling different input formats."""
		if (
			hasattr(self, "record_pos")
			and self.record_pos is not None
			and self.record_pos > 0
		):
			# Extended format - need to read from file
			assert self.record_size is not None
			with open(self.record_null, "rb") as f:
				f.seek(self.record_pos)
				return f.read(self.record_size - 1) + b"\0"
		# Simple format - record_null is already the data (string)
		elif isinstance(self.record_null, str):
			# Convert string to bytes with null terminator
			return (self.record_null + "\0").encode(self.encoding or "utf-8")
		else:
			# Already bytes
			return self.record_null


class MDictWriter:
	"""Writer for MDX (dictionary) and MDD (data) files with proper MDict sorting."""

	def __init__(  # noqa: PLR0913
		self,
		d: dict[str, Any] | list[Any],
		title: str,
		description: str,
		key_size: int = 32768,
		record_size: int = 65536,
		encrypt_index: bool = False,
		encoding: str = "utf8",
		compression_type: int = 2,
		version: str = "2.0",
		encrypt_key: bytes | None = None,
		register_by: str | None = None,
		user_email: str | None = None,
		user_device_id: str | None = None,
		is_mdd: bool = False,
		compact: str = "No",
		compat: str = "No",
	) -> None:
		"""
		Prepares the records for MDX/MDD file creation.

		d: dictionary mapping keys to values (strings for MDX, bytes for MDD)
		title: dictionary title
		description: dictionary description
		key_size: key block size in KB (used for key blocks)
		record_size: record block size in KB (used for record blocks and as base
			block_size)
		encoding: text encoding ("utf8", "utf16", "gbk", "big5")
		compression_type: 0=none, 1=lzo, 2=zlib
		version: format version ("2.0" or "1.2")
		is_mdd: True for MDD files, False for MDX files
		"""
		self._key_block_size = key_size
		self._record_block_size = record_size
		self._num_entries = len(d)
		self._title = title
		self._description = description
		self._encrypt_index = encrypt_index
		self._encrypt = encrypt_key is not None
		self._encrypt_key = encrypt_key
		if register_by not in {"email", "device_id", None}:
			raise ParameterError("Unknown register_by type")
		self._register_by = register_by
		self._user_email = user_email
		self._user_device_id = user_device_id
		self._compression_type = compression_type
		self._is_mdd = is_mdd
		self._compact = compact
		self._compat = compat

		self._setup_encoding(encoding, is_mdd)

		if version not in {"2.0", "1.2"}:
			raise ParameterError("Unknown version")
		self._version = version

		self._load_entries(d)
		self._build_blocks()

	def _setup_encoding(self, encoding: str, is_mdd: bool) -> None:
		"""Set up encoding parameters."""
		if not is_mdd:
			encoding = encoding.lower()
			if encoding in {"utf8", "utf-8"}:
				self._python_encoding = "utf_8"
				self._encoding = "UTF-8"
				self._encoding_length = 1
			elif encoding in {"utf16", "utf-16"}:
				self._python_encoding = "utf_16_le"
				self._encoding = "UTF-16"
				self._encoding_length = 2
			elif encoding == "gbk":
				self._python_encoding = "gbk"
				self._encoding = "GBK"
				self._encoding_length = 1
			elif encoding == "big5":
				self._python_encoding = "big5"
				self._encoding = "BIG5"
				self._encoding_length = 1
			else:
				raise ParameterError("Unknown encoding")
		else:
			self._python_encoding = "utf_16_le"
			self._encoding_length = 2

	@staticmethod
	def _make_simple_entry(key: str, value: str, python_encoding: str) -> dict[str, Any]:
		"""Build an extended entry from a simple key/value pair."""
		return {
			"key": key,
			"path": value,  # Store value directly
			"pos": 0,  # Not used for simple format
			"size": len((value + "\0").encode(python_encoding)),
		}

	def _load_entries(self, d: dict[str, Any] | list[Any]) -> None:
		"""Check input format (dict, list of tuples, list of dicts) and load it."""
		if isinstance(d, list) and d and isinstance(d[0], tuple) and len(d[0]) == 2:
			# List of tuples format: [(key, value), ...] - used for MDX text with
			# potential duplicates
			self._input_is_simple = True
			self._build_offset_table(
				[
					self._make_simple_entry(key, value, self._python_encoding)
					for key, value in d
				]
			)
		elif isinstance(d, list):
			# Extended format (list of dicts) - used for MDD data
			self._input_is_simple = False
			self._build_offset_table(d)
		elif d and isinstance(next(iter(d.values())), str):
			# Simple format dict[str, str] - used for MDX text
			self._input_is_simple = True
			self._build_offset_table(
				[
					self._make_simple_entry(key, value, self._python_encoding)
					for key, value in d.items()
				]
			)
		else:
			# Other dict format or empty
			self._input_is_simple = False
			self._build_offset_table(cast("list[dict[str, Any]]", d))

	def _build_blocks(self) -> None:
		"""Build key and record blocks along with their indexes."""
		self._block_size = self._key_block_size
		self._build_key_blocks()
		self._build_keyb_index()

		self._block_size = self._record_block_size
		self._build_record_blocks()
		self._build_recordb_index()

	def _mdict_sort_key(self, item: dict[str, Any]) -> str:
		"""Return the locale-transformed key used for MDict ordering."""
		key = item["key"].lower()
		if not self._is_mdd:
			key = _REGEX_STRIP.sub("", key)
		return locale.strxfrm(key)

	def _compare_links(self, item1: dict[str, Any], item2: dict[str, Any]) -> int:
		"""Order identical keys, keeping @@@LINK= entries from looping."""
		value1 = item1["path"].lower() if isinstance(item1["path"], str) else ""
		value2 = item2["path"].lower() if isinstance(item2["path"], str) else ""

		if value1.startswith("@@@link=") and value2.startswith("@@@link="):
			return 0
		if value1.startswith("@@@link="):
			return 1
		if value2.startswith("@@@link="):
			return -1
		return 0

	def _mdict_cmp(self, item1: dict[str, Any], item2: dict[str, Any]) -> int:
		"""Compare two entries following the MDict sort standard."""
		key1 = self._mdict_sort_key(item1)
		key2 = self._mdict_sort_key(item2)
		if key1 > key2:
			return 1
		if key1 < key2:
			return -1

		# longer keys sort first
		if len(key1) > len(key2):
			return -1
		if len(key1) < len(key2):
			return 1

		key1 = key1.rstrip(string.punctuation)
		key2 = key2.rstrip(string.punctuation)
		if key1 > key2:
			return -1
		if key1 < key2:
			return 1

		# https://github.com/digitalpalidictionary/dpd-db: link to link bug
		# prevention (08.03.2023)
		# When keys are identical, handle @@@LINK= entries specially
		if not self._is_mdd:  # Only for MDX files, not MDD
			return self._compare_links(item1, item2)

		return 0

	def _build_offset_table(self, items: list[dict[str, Any]]) -> None:
		"""One key own multi entry, so d is list"""
		items.sort(key=functools.cmp_to_key(self._mdict_cmp))

		self._offset_table = []
		offset = 0
		for record in items:
			key = record["key"]
			key_enc = key.encode(self._python_encoding)
			key_null = (key + "\0").encode(self._python_encoding)
			key_len = len(key_enc) // self._encoding_length

			self._offset_table.append(
				_OffsetTableEntry(
					key=key_enc,
					key_null=key_null,
					key_len=key_len,
					record_null=record["path"],
					record_size=record["size"],
					record_pos=record["pos"],
					offset=offset,
					encoding=self._python_encoding,
					is_mdd=self._is_mdd,
				)
			)
			offset += record["size"]
		self._total_record_len = offset

	def _split_blocks(self, block_type: type[_MdxBlock]) -> list[_MdxBlock]:
		"""Split entries into compressed blocks."""
		this_block_start = 0
		cur_size = 0
		blocks = []
		for ind in range(len(self._offset_table) + 1):
			t = self._offset_table[ind] if ind != len(self._offset_table) else None

			if ind == 0:
				flush = False  # nothing to flush yet
			elif ind == len(self._offset_table):
				flush = True  # always flush the last block
			elif t is not None and (
				cur_size + block_type._len_block_entry(t) > self._block_size
			):
				flush = True  # block would be too large
			else:
				flush = False

			if flush:
				blocks.append(
					block_type(
						self._offset_table[this_block_start:ind],
						self._compression_type,
						self._version,
					)
				)
				cur_size = 0
				this_block_start = ind

			if t is not None:
				cur_size += block_type._len_block_entry(t)
		return blocks

	def _build_key_blocks(self) -> None:
		"""Build compressed key blocks."""
		self._key_blocks = self._split_blocks(_MdxKeyBlock)

	def _build_record_blocks(self) -> None:
		"""Build compressed record blocks."""
		self._record_blocks = self._split_blocks(_MdxRecordBlock)

	def _build_keyb_index(self) -> None:
		"""Build the key block index."""
		decomp_data = b"".join(b.get_index_entry() for b in self._key_blocks)
		self._keyb_index_decomp_size = len(decomp_data)
		if self._version == "2.0":
			self._keyb_index = _mdx_compress(decomp_data, self._compression_type)
			if self._encrypt_index:
				self._keyb_index = _mdx_encrypt(self._keyb_index)
			self._keyb_index_comp_size = len(self._keyb_index)
		elif self._encrypt_index:
			raise ParameterError("Key index encryption not supported in version 1.2")
		else:
			self._keyb_index = decomp_data

	def _build_recordb_index(self) -> None:
		"""Build the record block index."""
		self._recordb_index = b"".join(b.get_index_entry() for b in self._record_blocks)
		self._recordb_index_size = len(self._recordb_index)

	def _write_key_sect(self, outfile: BinaryIO) -> None:
		"""Write the key section to file."""
		keyblocks_total_size = sum(len(b.get_block()) for b in self._key_blocks)
		if self._version == "2.0":
			preamble = struct.pack(
				b">QQQQQ",
				len(self._key_blocks),
				self._num_entries,
				self._keyb_index_decomp_size,
				self._keyb_index_comp_size,
				keyblocks_total_size,
			)
			preamble_checksum = struct.pack(b">L", zlib.adler32(preamble))
			if self._encrypt:
				assert self._encrypt_key is not None
				preamble = _salsa_encrypt(preamble, self._encrypt_key)
			outfile.write(preamble)
			outfile.write(preamble_checksum)
		else:
			preamble = struct.pack(
				b">LLLL",
				len(self._key_blocks),
				self._num_entries,
				self._keyb_index_decomp_size,
				keyblocks_total_size,
			)
			if self._encrypt:
				assert self._encrypt_key is not None
				preamble = _salsa_encrypt(preamble, self._encrypt_key)
			outfile.write(preamble)

		outfile.write(self._keyb_index)
		outfile.writelines(b.get_block() for b in self._key_blocks)

	def _write_record_sect(self, outfile: BinaryIO) -> None:
		"""Write the record section to file."""
		recordblocks_total_size = sum(len(b.get_block()) for b in self._record_blocks)
		format_str = b">QQQQ" if self._version == "2.0" else b">LLLL"
		outfile.write(
			struct.pack(
				format_str,
				len(self._record_blocks),
				self._num_entries,
				self._recordb_index_size,
				recordblocks_total_size,
			)
		)
		outfile.write(self._recordb_index)
		outfile.writelines(b.get_block() for b in self._record_blocks)

	def write(self, outfile: BinaryIO) -> None:
		"""Write the complete MDX/MDD file."""
		self._write_header(outfile)
		self._write_key_sect(outfile)
		self._write_record_sect(outfile)

	def _write_header(self, f: BinaryIO) -> None:
		"""Write the XML header."""
		encrypted = 0
		if self._encrypt_index:
			encrypted |= 2
		if self._encrypt:
			encrypted |= 1

		if self._encrypt and self._register_by == "email":
			register_by_str = "EMail"
			assert self._encrypt_key is not None
			if self._user_email is not None:
				regcode = encrypt_key(self._encrypt_key, email=self._user_email)
			else:
				regcode = ""
		elif self._encrypt and self._register_by == "device_id":
			register_by_str = "DeviceID"
			assert self._encrypt_key is not None
			if self._user_device_id is not None:
				regcode = encrypt_key(self._encrypt_key, device_id=self._user_device_id)
			else:
				regcode = ""
		else:
			register_by_str = ""
			regcode = ""

		if not self._is_mdd:
			header_string = (
				(
					"<Dictionary "
					'GeneratedByEngineVersion="{version}" '
					'RequiredEngineVersion="{version}" '
					'Encrypted="{encrypted}" '
					'Encoding="{encoding}" '
					'Format="Html" '
					'CreationDate="{date.year}-{date.month}-{date.day}" '
					'Compact="{compact}" '
					'Compat="{compat}" '
					'KeyCaseSensitive="No" '
					'Description="{description}" '
					'Title="{title}" '
					'DataSourceFormat="106" '
					'StyleSheet="" '
					'RegisterBy="{register_by_str}" '
					'RegCode="{regcode}"/>\r\n\x00'
				)
				.format(
					version=self._version,
					encrypted=encrypted,
					encoding=self._encoding,
					date=datetime.datetime.now(tz=datetime.UTC).date(),
					compact=self._compact,
					compat=self._compat,
					description=escape(self._description, quote=True),
					title=escape(self._title, quote=True),
					register_by_str=register_by_str,
					regcode=regcode,
				)
				.encode("utf_16_le")
			)
		else:
			header_string = (
				(
					"<Library_Data "
					'GeneratedByEngineVersion="{version}" '
					'RequiredEngineVersion="{version}" '
					'Encrypted="{encrypted}" '
					'Format="" '
					'CreationDate="{date.year}-{date.month}-{date.day}" '
					'Compact="No" '
					'Compat="No" '
					'KeyCaseSensitive="No" '
					'Description="{description}" '
					'Title="{title}" '
					'DataSourceFormat="106" '
					'StyleSheet="" '
					'RegisterBy="{register_by_str}" '
					'RegCode="{regcode}"/>\r\n\x00'
				)
				.format(
					version=self._version,
					encrypted=encrypted,
					date=datetime.datetime.now(tz=datetime.UTC).date(),
					description=escape(self._description, quote=True),
					title=escape(self._title, quote=True),
					register_by_str=register_by_str,
					regcode=regcode,
				)
				.encode("utf_16_le")
			)

		f.write(struct.pack(b">L", len(header_string)))
		f.write(header_string)
		f.write(struct.pack(b"<L", zlib.adler32(header_string) & 0xFFFFFFFF))


class _MdxBlock:
	"""Abstract base class for MDX blocks."""

	def __init__(
		self,
		offset_table: list[_OffsetTableEntry],
		compression_type: int,
		version: str,
	) -> None:
		"""Build compressed block data."""
		decomp_data = b"".join(type(self)._block_entry(t, version) for t in offset_table)
		self._decomp_size = len(decomp_data)
		comp_data = _mdx_compress(decomp_data, compression_type)
		self._comp_data: bytes | None = comp_data
		self._comp_size = len(comp_data)
		self._version = version

	def get_block(self) -> bytes:
		"""Return the compressed block data."""
		assert self._comp_data is not None
		return self._comp_data

	def get_index_entry(self) -> bytes:
		"""Return the index entry for this block."""
		raise NotImplementedError

	@staticmethod
	def _block_entry(t: _OffsetTableEntry, _version: str) -> bytes:
		"""Return data for a single entry."""
		raise NotImplementedError

	@staticmethod
	def _len_block_entry(t: _OffsetTableEntry) -> int:
		"""Return approximate size of an entry."""
		raise NotImplementedError


class _MdxRecordBlock(_MdxBlock):
	"""Represents a record block."""

	def __init__(
		self,
		offset_table: list[_OffsetTableEntry],
		compression_type: int,
		version: str,
	) -> None:
		"""Initialize record block."""
		_MdxBlock.__init__(self, offset_table, compression_type, version)

	def prepare(self) -> None:
		"""Prepare block for writing (no-op for now)."""

	def clean(self) -> None:
		"""Clean up after writing."""
		if hasattr(self, "_comp_data"):
			self._comp_data = None

	def get_index_entry(self) -> bytes:
		"""Return record block index entry."""
		format_str = b">QQ" if self._version == "2.0" else b">LL"
		return struct.pack(format_str, self._comp_size, self._decomp_size)

	@staticmethod
	def _block_entry(t: _OffsetTableEntry, _version: str) -> bytes:
		"""Return record data for entry."""
		return t.get_record_null()

	@staticmethod
	def _len_block_entry(t: _OffsetTableEntry) -> int:
		"""Return record size."""
		return (
			t.record_size
			if hasattr(t, "record_size") and t.record_size
			else len(t.get_record_null())
		)


class _MdxKeyBlock(_MdxBlock):
	"""Represents a key block."""

	def __init__(
		self,
		offset_table: list[_OffsetTableEntry],
		compression_type: int,
		version: str,
	) -> None:
		"""Initialize key block."""
		_MdxBlock.__init__(self, offset_table, compression_type, version)
		self._num_entries = len(offset_table)
		if version == "2.0":
			self._first_key = offset_table[0].key_null
			self._last_key = offset_table[-1].key_null
		else:
			self._first_key = offset_table[0].key
			self._last_key = offset_table[-1].key
		self._first_key_len = offset_table[0].key_len
		self._last_key_len = offset_table[-1].key_len

	@staticmethod
	def _block_entry(t: _OffsetTableEntry, version: str) -> bytes:
		"""Return key data for entry."""
		format_str = b">Q" if version == "2.0" else b">L"
		return struct.pack(format_str, t.offset) + t.key_null

	@staticmethod
	def _len_block_entry(t: _OffsetTableEntry) -> int:
		"""Return approximate key entry size."""
		return 8 + len(t.key_null)  # Approximate for version 2.0

	def get_index_entry(self) -> bytes:
		"""Return key block index entry."""
		if self._version == "2.0":
			long_format = b">Q"
			short_format = b">H"
		else:
			long_format = b">L"
			short_format = b">B"
		return (
			struct.pack(long_format, self._num_entries)
			+ struct.pack(short_format, self._first_key_len)
			+ self._first_key
			+ struct.pack(short_format, self._last_key_len)
			+ self._last_key
			+ struct.pack(long_format, self._comp_size)
			+ struct.pack(long_format, self._decomp_size)
		)
