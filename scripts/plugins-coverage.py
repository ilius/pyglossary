#!/usr/bin/env python3
"""
Report statement and branch coverage for every plugin in a Markdown table.

The script runs the test suite with coverage (unless the data file already
exists), then aggregates coverage over all source files of each plugin.

Example:
	python scripts/plugin-coverage.py
	python scripts/plugin-coverage.py --rerun --output /tmp/plugins.md

"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

rootDir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(rootDir))

import coverage

from pyglossary.glossary_v2 import Glossary


def pluginFiles(plugin) -> list[Path]:
	path = plugin.path
	if path.is_dir():
		return sorted(file for file in path.rglob("*.py") if file.is_file())
	modulePath = path.with_suffix(".py")
	if modulePath.is_file():
		return [modulePath]
	if path.is_file():
		return [path]
	return []


def countLOC(path: Path) -> int:
	lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
	return sum(1 for line in lines if line.strip() and not line.lstrip().startswith("#"))


def runTests(dataFile: Path) -> int:
	rcfile = rootDir / "pyproject.toml"
	testsDir = rootDir / "tests"
	testModules = sorted(path.stem for path in testsDir.glob("*_test.py"))
	command = [
		sys.executable,
		"-m",
		"coverage",
		"run",
		f"--rcfile={rcfile}",
		f"--data-file={dataFile}",
		"-m",
		"unittest",
		*testModules,
	]
	print("+", " ".join(command))
	result = subprocess.run(command, cwd=testsDir, check=False)
	if result.returncode != 0:
		print(
			f"Test suite failed with exit code {result.returncode}",
			file=sys.stderr,
		)
	return result.returncode


def formatPercent(covered: int, total: int) -> str:
	if total == 0:
		return "n/a"
	return f"{covered / total * 100:.2f}%"


def collectRows(dataFile: Path) -> list[tuple[str, int, int, int, int, int]]:
	cov = coverage.Coverage(
		config_file=rootDir / "pyproject.toml",
		data_file=str(dataFile),
	)
	cov.load()

	pluginsDir = (rootDir / "pyglossary" / "plugins").resolve()
	rows = []
	plugins = sorted(Glossary.plugins.values(), key=lambda plugin: plugin.lname)
	for plugin in plugins:
		if not plugin.path.resolve().is_relative_to(pluginsDir):
			continue
		files = pluginFiles(plugin)
		loc = 0
		stmtCovered = 0
		stmtTotal = 0
		branchCovered = 0
		branchTotal = 0
		for file in files:
			loc += countLOC(file)
			analysis = cov._analyze(str(file.resolve()))
			stmtTotal += len(analysis.statements)
			stmtCovered += len(analysis.statements - analysis.missing)
			for total, covered in analysis.branch_stats().values():
				branchTotal += total
				branchCovered += covered
		rows.append(
			(plugin.lname, loc, stmtCovered, stmtTotal, branchCovered, branchTotal),
		)
	return rows


def renderMarkdown(rows: list[tuple[str, int, int, int, int, int]]) -> str:
	rows = sorted(
		rows,
		key=lambda row: (
			row[5] == 0,
			row[4] / row[5] if row[5] else 0,
		),
	)
	lines = [
		"# Plugin coverage",
		"",
		"Statement and branch coverage aggregated over each plugin's source files.",
		"LOC counts non-blank, non-comment lines.",
		"",
		"| lname | LOC | statement coverage | branch coverage |",
		"| --- | ---: | ---: | ---: |",
	]
	for lname, loc, stmtCovered, stmtTotal, branchCovered, branchTotal in rows:
		lines.append(
			f"| {lname} | {loc} | {formatPercent(stmtCovered, stmtTotal)} "
			f"| {formatPercent(branchCovered, branchTotal)} |",
		)
	return "\n".join(lines) + "\n"


def main() -> int:
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument(
		"--data-file",
		default=str(rootDir / ".coverage.plugins"),
		help="coverage data file (default: .coverage.plugins in the repo root)",
	)
	parser.add_argument(
		"--output",
		default=str(rootDir / "plugins-coverage.md"),
		help="output Markdown file (default: plugins-coverage.md in the repo root)",
	)
	parser.add_argument(
		"--rerun",
		action="store_true",
		help="run the test suite even if the coverage data file already exists",
	)
	args = parser.parse_args()

	dataFile = Path(args.data_file).resolve()
	outputFile = Path(args.output).resolve()

	exitCode = 0
	if args.rerun or not dataFile.is_file():
		exitCode = runTests(dataFile)
		if not dataFile.is_file():
			print(f"Coverage data file was not created: {dataFile}", file=sys.stderr)
			return exitCode or 1

	Glossary.init(usePluginsJson=False, skipDisabledPlugins=False)
	rows = collectRows(dataFile)
	outputFile.write_text(renderMarkdown(rows), encoding="utf-8")
	print(f"Wrote {outputFile}")
	return exitCode


if __name__ == "__main__":
	raise SystemExit(main())
