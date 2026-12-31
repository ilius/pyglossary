"""
Filesystem and process helpers for conversion workflows.

Includes non-normalizing ``abspath2``, recursive file listing and counting,
safe ``rmtree``, ``runDictzip`` for StarDict compression, temporary-directory
context manager ``indir``, and optional memory-usage logging.

This module is used in plugins.
"""

from __future__ import annotations

import logging
import os
import shutil
from os.path import isabs, join, normpath
from pathlib import Path
from typing import TYPE_CHECKING, Self

from pyglossary.core import pip
from pyglossary.logger import TRACE, trace

if TYPE_CHECKING:
	from collections.abc import Callable, Iterable
	from types import TracebackType

__all__ = [
	"abspath2",
	"countFilesRecursive",
	"indir",
	"listFilesRecursiveRelPath",
	"rmtree",
	"runDictzip",
	"showMemoryUsage",
]

log = logging.getLogger("pyglossary")


def abspath2(path: str) -> str:
	"""
	Return an absolute path, but without normalization.
	Because os.path.abspath does normalize.
	"""
	path = os.fspath(path)
	if not isabs(path):
		path = join(os.getcwd(), path)
	return path


class indir:
	"""
	mkdir + chdir shortcut to use with `with` statement.

	>>> print(os.getcwd())  # -> "~/projects"
	>>> with indir('my_directory', create=True):
	>>>     print(os.getcwd())  # -> "~/projects/my_directory"
	>>>     # do some work inside new 'my_directory'...
	>>> print(os.getcwd())  # -> "~/projects"
	>>> # automatically return to previous directory.
	"""

	def __init__(
		self,
		directory: str,
		create: bool = False,
		clear: bool = False,
	) -> None:
		self.old_pwd: str | None = None
		self.dir = directory
		self.create = create
		self.clear = clear

	def __enter__(self) -> Self:
		self.old_pwd = os.getcwd()
		if os.path.exists(self.dir):
			if self.clear:
				log.debug(f"indir: removing {self.dir}")
				shutil.rmtree(self.dir)
				os.makedirs(self.dir)
		elif self.create:
			os.makedirs(self.dir)
		os.chdir(self.dir)
		return self

	def __exit__(
		self,
		exc_type: type[BaseException] | None,
		exc_val: BaseException | None,
		exc_tb: TracebackType | None,
	) -> None:
		if self.old_pwd:
			os.chdir(self.old_pwd)
		self.old_pwd = None


def _idzip(filename: str | Path) -> bool:
	try:
		from idzip import compressor
	except ModuleNotFoundError:
		return False
	filename = Path(filename)
	destination = filename.parent / (filename.name + ".dz")
	try:
		with open(filename, "rb") as inp_file, open(destination, "wb") as out_file:
			inputInfo = os.fstat(inp_file.fileno())
			log.debug("compressing %s to %s with idzip", filename, destination)
			compressor.compress(
				inp_file,
				inputInfo.st_size,
				out_file,
				filename.name,
				int(inputInfo.st_mtime),
			)
		filename.unlink()
	except OSError as error:
		log.error(str(error))
		return False
	return True


def _dictzip(filename: str | Path) -> bool:
	import subprocess

	dictzipCmd = shutil.which("dictzip")
	if not dictzipCmd:
		return False
	log.debug(f"dictzip command: {dictzipCmd!r}")
	try:
		subprocess.run(
			[dictzipCmd, filename],
			check=True,
			stdout=subprocess.PIPE,
			stderr=subprocess.STDOUT,
		)
	except subprocess.CalledProcessError as proc_err:
		err_msg = proc_err.output.decode("utf-8").replace("\n", ";")
		retcode = proc_err.returncode
		log.error(f"dictzip exit {retcode}: {err_msg}")
	return True


def runDictzip(filename: str | Path, method: str = "") -> None:
	"""Compress file into dictzip format."""
	res = None
	if method in {"", "idzip"}:
		res = _idzip(filename)
	if not res and method in {"", "dictzip"}:
		res = _dictzip(filename)
	if not res:
		log.warning(
			"Dictzip compression requires idzip module or dictzip utility,"
			f" run `{pip} install python-idzip` to install or make sure"
			" dictzip is in your $PATH",
		)


def _rmtreeError(
	_func: Callable,  # type: ignore[type-arg]
	_direc: str,
	exc_info: tuple[type[BaseException], BaseException, TracebackType],
) -> None:
	if exc_info is None:
		return
	_, exc_val, _ = exc_info
	log.error(exc_val)


def _rmtreeException(
	_func: Callable,  # type: ignore[type-arg]
	_direc: str,
	exc_val: BaseException,
) -> None:
	log.error(exc_val)


def _rmtree(direc: str) -> None:
	# in Python 3.12, onexc is added and onerror is deprecated
	# https://github.com/python/cpython/blob/main/Lib/shutil.py
	log.debug(f"_rmtree: removing {direc}")
	shutil.rmtree(direc, onexc=_rmtreeException)


def rmtree(direc: str) -> None:
	from os.path import isdir

	try:
		for _ in range(2):
			if not isdir(direc):
				break
			_rmtree(direc)
	except Exception:
		log.exception(f"error removing directory: {direc}")


def showMemoryUsage() -> None:
	if log.level > TRACE:
		return
	try:
		import psutil
	except ModuleNotFoundError:
		return
	usage = psutil.Process(os.getpid()).memory_info().rss // 1024
	trace(log, f"Memory Usage: {usage:,} kB")


# def listFilesRecursive(direc: str) -> Iterable[str]:
# 	"""
# 	Iterate over full paths of all files (directly/indirectly)
# 	inside given directory.
# 	"""
# 	for root, _subDirs, files in os.walk(direc):
# 		for fname in files:
# 			yield join(root, fname)


def listFilesRecursiveRelPath(direc: str) -> Iterable[str]:
	"""
	Iterate over relative paths of all files (directly/indirectly)
	inside given directory.
	"""
	if not direc:
		return
	direc = normpath(direc)  # remove trailing slash/sep or leading "./"
	direcLen = len(direc) + 1
	for root, _subDirs, files in os.walk(direc):
		rootRel = root[direcLen:]
		for fname in files:
			yield join(rootRel, fname)


def countFilesRecursive(direc: str) -> int:
	"""Return number of all files (directly/indirectly) inside given directory."""
	if not direc:
		return 0
	return sum(len(files) for _root, _dirs, files in os.walk(direc))


# if __name__ == "__main__":
# 	for direc in sys.argv[1:]:
# 		print(list(listFilesRecursiveRelPath(direc)))
