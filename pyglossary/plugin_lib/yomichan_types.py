"""
Yomichan-compatible term bank type definitions.

Defines typed structures for Yomichan JSON term bank fields, index metadata,
and structured definitions. Shared by the Yomichan and EPWING plugins through
``pyglossary.plugin_lib``.
"""

from __future__ import annotations

from typing import Literal, NotRequired, Required

from typing_extensions import TypedDict

__all__ = ["DefinitionObj", "StructuredContent", "YomichanDefinition"]


class DefinitionString(TypedDict):
	"""Definition String."""

	type: Literal["text"]
	text: str


class DefinitionImage(TypedDict, total=False):
	"""Definition Image."""

	type: Required[Literal["image"]]
	path: Required[str]
	width: int
	height: int
	title: str
	alt: str
	description: str
	pixelated: bool
	imageRendering: Literal["auto", "pixelated", "crisp=edges"]
	appearance: Literal["auto", "monochrome"]
	background: bool
	collapsed: bool
	collapsible: bool


class DefinitionStructContent(TypedDict):
	"""Definition Struct Content."""

	type: Literal["structured-content"]
	content: StructuredContent


type DefinitionObj = DefinitionString | DefinitionImage | DefinitionStructContent
type YomichanDefinition = str | DefinitionObj | tuple[str, list[str]]


type DataAttributes = dict[str, str]
type StyleAttributes = dict[str, str | int]


class EmptyTagStructContent(TypedDict):
	"""Empty Tag Struct Content."""

	tag: Literal["br"]
	data: NotRequired[DataAttributes]


class GenericContainerStructContent(TypedDict, total=False):
	"""Generic Container Struct Content."""

	tag: Required[Literal["ruby", "rt", "rp", "table", "thead", "tbody", "tfoot", "tr"]]
	content: StructuredContent
	data: DataAttributes
	lang: str


class TableStructContent(TypedDict, total=False):
	"""Table Struct Content."""

	tag: Required[Literal["td", "th"]]
	content: StructuredContent
	data: DataAttributes
	colSpan: int
	rowSpan: int
	style: StyleAttributes
	lang: str


class StylishContainerStructContent(TypedDict, total=False):
	"""Stylish Container Struct Content."""

	tag: Required[Literal["span", "div", "ol", "ul", "li", "details", "summary"]]
	content: StructuredContent
	data: DataAttributes
	style: StyleAttributes
	# Hover text
	title: str
	open: bool
	lang: str


class ImageTagStructContent(TypedDict, total=False):
	"""Image Tag Struct Content."""

	tag: Required[Literal["img"]]
	data: DataAttributes
	path: Required[str]
	width: float
	height: float
	# Hover text
	title: str
	alt: str
	description: str
	pixelated: bool
	imageRendering: Literal["auto", "pixelated", "crisp=edges"]
	appearance: Literal["auto", "monochrome"]
	background: bool
	collapsed: bool
	collapsible: bool
	verticalAlign: Literal[
		"baseline", "sub", "super", "text-top", "text-bottom", "middle", "top", "bottom"
	]  # noqa: E501
	border: str
	borderRadius: str
	# The units for the width and height
	sizeUnits: Literal["px", "em"]


class LinkTagStructContent(TypedDict, total=False):
	"""Link Tag Struct Content."""

	tag: Required[Literal["a"]]
	content: StructuredContent
	href: Required[str]
	lang: str


type StructuredContentObj = (
	EmptyTagStructContent
	| GenericContainerStructContent
	| TableStructContent
	| StylishContainerStructContent
	| ImageTagStructContent
	| LinkTagStructContent
)
type StructuredContent = str | list[StructuredContent] | StructuredContentObj
