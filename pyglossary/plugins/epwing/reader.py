"""
Read Japanese EPWING CD-ROM dictionary catalogs.

Walks EPWING directory structure through the ``converter`` module and emits
headwords with HTML definitions. The convert step produces an intermediate
Yomichan-compatible package which is parsed by the shared package reader in
``pyglossary.plugin_lib``.
"""

from __future__ import annotations

import os
import tempfile
from typing import TYPE_CHECKING

from pyglossary.core import log
from pyglossary.plugin_lib.yomichan_package import YomichanPackageReader

if TYPE_CHECKING:
	from pyglossary.stubs.glossary_types import ReaderGlossaryType

__all__ = ["Reader"]


class Reader(YomichanPackageReader):
	"""Read EPWING glossary files."""

	defiFormats = ["h", "m"]

	useByteProgress = False
	compressions = ["zip"]

	def __init__(self, glos: ReaderGlossaryType) -> None:
		super().__init__(glos, label="EPWING")
		self._temp_zip_path = ""
		self.filename = ""

	def open(self, filename: str) -> None:
		self.filename = filename
		if not os.path.isdir(filename):
			# If it's the CATALOGS file, use its parent directory
			if os.path.basename(filename).upper() == "CATALOGS":
				filename = os.path.dirname(filename)
			else:
				raise ValueError(f"EPWING: Input should be a directory, got {filename}")

		# Check for CATALOGS
		catalogs_path = os.path.join(filename, "CATALOGS")
		if not os.path.exists(catalogs_path):
			catalogs_path = os.path.join(filename, "catalogs")
			if not os.path.exists(catalogs_path):
				raise ValueError(f"EPWING: CATALOGS not found in {filename}")

		# Create a temporary file for the intermediate Yomichan package
		temp_dir = tempfile.gettempdir()
		self._temp_zip_path = os.path.join(
			temp_dir, f"pyglossary_epwing_{os.path.basename(filename)}.zip"
		)

		log.info(f"EPWING: Converting {filename} to temporary Yomichan format...")

		from .converter import convert_epwing_to_yomichan

		try:
			convert_epwing_to_yomichan(filename, self._temp_zip_path)
		except Exception as e:
			log.debug("EPWING: Conversion failed", exc_info=True)
			raise RuntimeError(f"EPWING conversion failed: {e}") from e

		log.info("EPWING: Conversion to Yomichan format successful.")

		super().open(self._temp_zip_path)

	def close(self) -> None:
		super().close()
		if self._temp_zip_path and os.path.exists(self._temp_zip_path):
			try:
				os.remove(self._temp_zip_path)
			except OSError:
				pass
		self._temp_zip_path = ""
