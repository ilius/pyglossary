#!/usr/bin/env python3
"""Check that Python versions in pyproject.toml match the test workflow."""

from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PYPROJECT_TOML = ROOT / "pyproject.toml"
TEST_WORKFLOW = ROOT / ".github" / "workflows" / "test.yml"

CLASSIFIER_PREFIX = "Programming Language :: Python :: "
CLASSIFIER_VERSION_RE = re.compile(
	"^" + re.escape(CLASSIFIER_PREFIX) + r"(\d+)\.(\d+)$",
)
CLASSIFIER_LINE_RE = re.compile(
	r'^(\s*)"' + re.escape(CLASSIFIER_PREFIX) + r'(\d+)\.(\d+)",\s*$',
)
MATRIX_RE = re.compile(r"^(\s*)matrix:\s*$")
WORKFLOW_PYTHON_KEY_RE = re.compile(r"^(\s*)python-version:\s*(.*)$")
LIST_ITEM_RE = re.compile(r"^\s*-\s*[\"']?(\d+\.\d+)[\"']?\s*$")
INLINE_VERSION_RE = re.compile(r"[\"']?(\d+\.\d+)[\"']?")

Version = tuple[int, int]


def version_short(version: Version) -> str:
	return f"{version[0]}.{version[1]}"


def parse_version(value: str) -> Version:
	major, minor = value.split(".", 1)
	return int(major), int(minor)


def indent_width(line: str) -> int:
	return len(line) - len(line.lstrip())


def read_pyproject_versions() -> list[Version]:
	with PYPROJECT_TOML.open("rb") as file:
		project = tomllib.load(file)
	classifiers = project.get("project", {}).get("classifiers", [])
	versions: set[Version] = set()
	for classifier in classifiers:
		match = CLASSIFIER_VERSION_RE.match(classifier)
		if match:
			versions.add((int(match.group(1)), int(match.group(2))))
	return sorted(versions)


def read_workflow_list(
	lines: list[str],
	start: int,
	key_indent: int,
) -> tuple[list[Version], int]:
	versions: list[Version] = []
	index = start
	while index < len(lines):
		line = lines[index]
		if not line.strip():
			index += 1
			continue
		if indent_width(line) <= key_indent:
			break
		match = LIST_ITEM_RE.match(line)
		if match is None:
			break
		versions.append(parse_version(match.group(1)))
		index += 1
	return versions, index


def read_workflow_versions() -> list[Version]:
	lines = TEST_WORKFLOW.read_text(encoding="utf-8").splitlines()
	versions: set[Version] = set()
	index = 0
	while index < len(lines):
		matrix_match = MATRIX_RE.match(lines[index])
		if matrix_match is None:
			index += 1
			continue
		matrix_indent = len(matrix_match.group(1))
		index += 1
		while index < len(lines):
			line = lines[index]
			if line.strip() and indent_width(line) <= matrix_indent:
				break
			key_match = WORKFLOW_PYTHON_KEY_RE.match(line)
			if key_match is None:
				index += 1
				continue
			key_indent = len(key_match.group(1))
			inline_value = key_match.group(2).strip()
			if inline_value:
				for version in INLINE_VERSION_RE.findall(inline_value):
					versions.add(parse_version(version))
				index += 1
				continue
			listed_versions, index = read_workflow_list(lines, index + 1, key_indent)
			versions.update(listed_versions)
	return sorted(versions)


def classifier_lines(versions: list[Version], indent: str) -> list[str]:
	return [
		f'{indent}"{CLASSIFIER_PREFIX}{version_short(version)}",\n'
		for version in versions
	]


def find_classifiers_block(lines: list[str]) -> tuple[int, int]:
	start: int | None = None
	for index, line in enumerate(lines):
		if start is None:
			if line.startswith("classifiers = ["):
				start = index
			continue
		if line.strip() == "]":
			return start, index
	raise ValueError("failed to find project.classifiers in pyproject.toml")


def collect_classifiers(block: list[str]) -> tuple[list[Version], str]:
	versions: list[Version] = []
	indent = "\t"
	for line in block:
		match = CLASSIFIER_LINE_RE.match(line)
		if match is None:
			continue
		versions.append((int(match.group(2)), int(match.group(3))))
		indent = match.group(1)
	return versions, indent


def insert_classifiers(
	block: list[str],
	versions: list[Version],
	indent: str,
) -> list[str]:
	new_block: list[str] = []
	inserted = False
	for line in block:
		if CLASSIFIER_LINE_RE.match(line):
			if not inserted:
				new_block.extend(classifier_lines(versions, indent))
				inserted = True
			continue
		new_block.append(line)
	if not inserted:
		new_block.extend(classifier_lines(versions, indent))
	return new_block


def update_pyproject_classifiers(missing: list[Version]) -> None:
	lines = PYPROJECT_TOML.read_text(encoding="utf-8").splitlines(keepends=True)
	start, end = find_classifiers_block(lines)
	block = lines[start + 1 : end]
	existing, indent = collect_classifiers(block)
	versions = sorted(set(existing) | set(missing))
	new_block = insert_classifiers(block, versions, indent)
	PYPROJECT_TOML.write_text(
		"".join(lines[: start + 1] + new_block + lines[end:]),
		encoding="utf-8",
	)


def main() -> int:
	pyproject_versions = read_pyproject_versions()
	workflow_versions = read_workflow_versions()

	if not workflow_versions:
		print(
			f"Error: no Python versions found in {TEST_WORKFLOW.relative_to(ROOT)}",
			file=sys.stderr,
		)
		return 1

	extra = [
		version for version in pyproject_versions if version not in workflow_versions
	]
	if extra:
		print(
			"Error: Python version(s) in pyproject.toml missing from "
			f"{TEST_WORKFLOW.relative_to(ROOT)}: "
			f"{', '.join(version_short(version) for version in extra)}",
			file=sys.stderr,
		)
		return 1

	missing = [
		version for version in workflow_versions if version not in pyproject_versions
	]
	if not missing:
		print("Python versions in pyproject.toml match the test workflow.")
		return 0

	update_pyproject_classifiers(missing)
	display = ", ".join(version_short(version) for version in missing)
	subject = f"build(pyproject): add Python {display} classifier"
	if len(missing) > 1:
		subject += "s"
	subprocess.run(["git", "add", str(PYPROJECT_TOML)], check=True)
	subprocess.run(["git", "commit", "-m", subject], check=True)
	subprocess.run(["git", "show"], check=False)
	print(f"Added Python version(s) to pyproject.toml: {display}")
	return 0


if __name__ == "__main__":
	sys.exit(main())
