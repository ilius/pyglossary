"""
Read Yomichan browser-extension term bank ZIP packages.

Unpacks ``.zip`` archives of JSON term banks and reconstructs glossary entries
with readings, tags, and structured definitions. The package parsing itself is
shared with the EPWING reader through ``pyglossary.plugin_lib``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pyglossary.plugin_lib.yomichan_package import (
	YomichanPackageReader,
)
from pyglossary.plugin_lib.yomichan_package import (
	readSubStructuredContent as _readSubStructuredContent,
)

if TYPE_CHECKING:
	from pyglossary.stubs.glossary_types import ReaderGlossaryType

__all__ = ["Reader", "_readSubStructuredContent"]


class Reader(YomichanPackageReader):
	"""Read Yomichan glossary files."""

	defiFormats = ["h", "m", "b"]

	useByteProgress = False
	compressions = ["zip"]

	def __init__(self, glos: ReaderGlossaryType) -> None:
		super().__init__(glos, label="Yomichan")
