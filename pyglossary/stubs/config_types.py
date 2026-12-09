"""
Typed schema for user configuration values.

``ConfigType`` is a ``TypedDict`` describing optional PyGlossary settings such as
``auto_sqlite``, HTML cleanup flags, RTL handling, and duplicate-term
prevention. Used by the UI and CLI when reading ``config.toml``.
"""

from typing import NotRequired, TypedDict

__all__ = ["ConfigType"]

# NotRequired is added in Python 3.11


class ConfigType(TypedDict):
	"""Configuration schema type."""

	log_time: NotRequired[bool]
	cleanup: NotRequired[bool]
	auto_sqlite: NotRequired[bool]
	lower: NotRequired[bool]
	utf8_check: NotRequired[bool]
	resources: NotRequired[bool]
	rtl: NotRequired[bool]
	remove_html: NotRequired[str]
	remove_html_all: NotRequired[bool]
	extract_inline_html_images: NotRequired[bool]
	normalize_html: NotRequired[bool]
	save_info_json: NotRequired[bool]
	prevent_duplicate_terms: NotRequired[bool]
	skip_term_regex: NotRequired[str]
	trim_arabic_diacritics: NotRequired[bool]
	unescape_term_links: NotRequired[bool]
	# ui.cmd.color.enable.unix: bool
	# ui.cmd.color.enable.windows: bool
	# ui.cmd.color.critical: int
	# ui.cmd.color.error: int
	# ui.cmd.color.warning: int
	# ui.cmdi.prompt.indent.str: str
	# ui.cmdi.prompt.indent.color: int
	# ui.cmdi.prompt.msg.color: int
	# ui.cmdi.msg.color: int
	# ui.auto_set_format: bool
	# ui.tk.progressbar.color.fill: str
	# ui.tk.progressbar.color.background: str
	# ui.tk.progressbar.color.text: str
	# ui.tk.progressbar.font: str
