"""
This module is used in plugins.

Compression helpers for glossary input and output files.

Opens files transparently with ``gzip``, ``bz2``, or ``lzma`` based on the filename
extension, and provides ``compress`` / ``uncompress`` utilities plus
``zipFileOrDir`` for packaging dictionary output. Supported extensions are listed
in ``stdCompressions``.
"""

from __future__ import annotations

import logging
import os
from os.path import join
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
	import io
	from collections.abc import Callable


stdCompressions = ("gz", "bz2", "lzma")

log = logging.getLogger("pyglossary")

__all__ = [
	"compress",
	"compressionOpen",
	"compressionOpenFunc",
	"stdCompressions",
	"uncompress",
]


def compressionOpenFunc(c: str) -> Callable | None:  # type: ignore[type-arg]
	if not c:
		return open
	if c == "gz":
		import gzip

		return gzip.open
	if c == "bz2":
		import bz2

		return bz2.open
	if c == "lzma":
		import lzma

		return lzma.open
	if c == "dz":
		import gzip

		return gzip.open
	return None


def compressionOpen(
	filename: str,
	dz: bool = False,
	**kwargs: Any,
) -> io.IOBase:
	from os.path import splitext

	filenameNoExt, ext = splitext(filename)
	ext = ext.lower().lstrip(".")
	if "newline" in kwargs:
		log.info(f"compressionOpen: {kwargs=}")
	try:
		int(ext)
	except ValueError:
		pass
	else:
		_, ext = splitext(filenameNoExt)
		ext = ext.lower().lstrip(".")
	if ext in stdCompressions or (dz and ext == "dz"):
		openFunc = compressionOpenFunc(ext)
		if not openFunc:
			raise RuntimeError(f"no compression found for {ext=}")
		file = openFunc(filename, **kwargs)
		file.compression = ext
		return cast("io.IOBase", file)
	return cast("io.IOBase", open(filename, **kwargs))  # noqa: SIM115


def _stripTrailingSep(filename: str) -> str:
	# A trailing separator would put the zip file inside the directory
	# being zipped ("dictdir/.zip"), and removing the directory after
	# zipping would delete the zip file along with it.
	seps = os.sep + (os.altsep or "")
	return filename.rstrip(seps) or filename


def zipFileOrDir(filename: str) -> None:
	import shutil
	from os.path import (
		isdir,
		isfile,
		split,
	)

	from .repro_zipfile import ReproducibleZipFile as ZipFile
	from .utils.os_utils import indir

	filename = _stripTrailingSep(filename)

	def _zipFileAdd(zf: ZipFile, filename: str) -> None:
		if isfile(filename):
			zf.write(filename)
			return
		if not isdir(filename):
			raise OSError(f"Not a file or directory: {filename}")
		if not os.listdir(filename):
			# Keep empty directories in the zip file.
			zf.write(filename)
			return
		for subFname in os.listdir(filename):
			_zipFileAdd(zf, join(filename, subFname))

	with ZipFile(f"{filename}.zip", mode="w") as zf:
		if isdir(filename):
			dirn, name = split(filename)
			with indir(filename):
				for subFname in os.listdir(filename):
					_zipFileAdd(zf, subFname)

			log.debug(f"zipFileOrDir: removing {filename}")
			shutil.rmtree(filename)
			return

		dirn, name = split(filename)
		files = [name]

		if isdir(f"{filename}_res"):
			files.append(f"{name}_res")

		with indir(dirn):
			for fname in files:
				_zipFileAdd(zf, fname)


def compress(filename: str, compression: str) -> str:
	"""
	Filename is the existing file path.

	supported compressions: "gz", "bz2", "lzma", "zip".
	"""
	import shutil
	from os.path import isfile

	log.info(f"Compressing {filename!r} with {compression!r}")

	if compression == "zip":
		filename = _stripTrailingSep(filename)
	compFilename = f"{filename}.{compression}"
	if compression in stdCompressions:
		openFunc = compressionOpenFunc(compression)
		if not openFunc:
			raise RuntimeError(f"invalid {compression=}")
		with openFunc(compFilename, mode="wb") as dest:
			with open(filename, mode="rb") as source:
				shutil.copyfileobj(source, dest)
		return compFilename

	if compression == "zip":
		try:
			os.remove(compFilename)
		except OSError:
			pass
		try:
			zipFileOrDir(filename)
		except Exception as e:
			log.error(
				f'{e}\nFailed to compress file "{filename}"',
			)
	else:
		raise ValueError(f"unexpected {compression=}")

	if isfile(compFilename):
		return compFilename

	return filename


def uncompress(srcFilename: str, dstFilename: str, compression: str) -> None:
	"""
	Filename is the existing file path.

	supported compressions: "gz", "bz2", "lzma".
	"""
	import shutil

	log.info(f"Uncompressing {srcFilename!r} to {dstFilename!r}")

	if compression in stdCompressions:
		openFunc = compressionOpenFunc(compression)
		if not openFunc:
			raise RuntimeError(f"invalid {compression=}")
		with openFunc(srcFilename, mode="rb") as source:
			with open(dstFilename, mode="wb") as dest:
				shutil.copyfileobj(source, dest)
		return

	# TODO: if compression == "zip":
	raise ValueError(f"unsupported compression {compression!r}")
