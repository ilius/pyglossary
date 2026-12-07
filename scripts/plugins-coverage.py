#!/usr/bin/env python3
"""
Report statement and branch coverage for every plugin in a Markdown table.

Coverage for each plugin comes from that plugin's own test modules. Plugins
without test modules get zero coverage, even if other tests import them.

Example:
	python scripts/plugins-coverage.py
	python scripts/plugins-coverage.py --rerun --output /tmp/plugins.md

"""

from __future__ import annotations

import argparse
import subprocess
import sys
import warnings
from pathlib import Path

rootDir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(rootDir))

import coverage

from pyglossary.glossary_v2 import Glossary


def pluginStem(plugin) -> str:
	return plugin.moduleName.split(".")[-1]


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


def findTestFiles(plugin, knownStems: set[str]) -> list[Path]:
	testsDir = rootDir / "tests"
	stems = [pluginStem(plugin)]
	if plugin.lname not in stems:
		stems.append(plugin.lname)

	testFiles: list[Path] = []
	for stem in stems:
		for testFile in sorted(testsDir.glob(f"{stem}_glos_test.py")):
			if testFile not in testFiles:
				testFiles.append(testFile)
		plainTestFile = testsDir / f"{stem}_test.py"
		if plainTestFile.is_file() and plainTestFile not in testFiles:
			testFiles.append(plainTestFile)
		for testFile in sorted(testsDir.glob(f"{stem}_*_glos_test.py")):
			testStem = testFile.name[: -len("_glos_test.py")]
			if testStem in knownStems:
				continue
			if testFile not in testFiles:
				testFiles.append(testFile)
	return testFiles


def countLOC(path: Path) -> int:
	lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
	return sum(1 for line in lines if line.strip() and not line.lstrip().startswith("#"))


def createEmptyDataFile(path: Path) -> None:
	if path.is_file():
		return
	with warnings.catch_warnings():
		warnings.simplefilter("ignore")
		cov = coverage.Coverage(data_file=str(path), branch=True)
		cov.start()
		cov.stop()
		cov.save()


def runTests(plugin, testFiles: list[Path], dataFile: Path) -> int:
	rcfile = rootDir / "pyproject.toml"
	testsDir = rootDir / "tests"
	testModules = [testFile.stem for testFile in testFiles]
	print(f"Running tests for {plugin.lname}: {', '.join(testModules)}")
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
	result = subprocess.run(command, cwd=testsDir, check=False)
	if result.returncode != 0:
		print(
			f"Tests for {plugin.lname} failed with exit code {result.returncode}",
			file=sys.stderr,
		)
	return result.returncode


def formatPercent(covered: int, total: int) -> str:
	if total == 0:
		return "n/a"
	return f"{covered / total * 100:.2f}%"


def collectRows(
	dataDir: Path,
	rerun: bool,
) -> tuple[list[tuple[str, int, int, int, int, int]], int]:
	pluginsDir = (rootDir / "pyglossary" / "plugins").resolve()
	allPlugins = list(Glossary.plugins.values())
	knownStems = {pluginStem(plugin) for plugin in allPlugins}
	knownStems |= {plugin.lname for plugin in allPlugins}

	emptyDataFile = dataDir / "_no_tests.cover"
	createEmptyDataFile(emptyDataFile)

	exitCode = 0
	rows = []
	plugins = sorted(allPlugins, key=lambda plugin: plugin.lname)
	for plugin in plugins:
		if not plugin.path.resolve().is_relative_to(pluginsDir):
			continue
		if not plugin.enable:
			continue
		if plugin.lname in (
			"html_dir",
			"dicformids",
			"almaany",
			"makindo_medical",
			"dict_cc",
			"dict_cc_split",
			"wordset",
			"anki_apkg",
			"dikt_json",
		):
			continue

		testFiles = findTestFiles(plugin, knownStems)
		if testFiles:
			dataFile = dataDir / f"{plugin.lname}.cover"
			if rerun or not dataFile.is_file():
				exitCode = runTests(plugin, testFiles, dataFile) or exitCode
			if not dataFile.is_file():
				dataFile = emptyDataFile
		else:
			dataFile = emptyDataFile

		cov = coverage.Coverage(
			config_file=rootDir / "pyproject.toml",
			data_file=str(dataFile),
		)
		cov.load()

		loc = 0
		stmtCovered = 0
		stmtTotal = 0
		branchCovered = 0
		branchTotal = 0
		for file in pluginFiles(plugin):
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
	return rows, exitCode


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
		"--data-dir",
		default=str(rootDir / ".coverage-plugins"),
		help="directory for per-plugin coverage data (default: .coverage-plugins)",
	)
	parser.add_argument(
		"--output",
		default=str(rootDir / "plugins-coverage.md"),
		help="output Markdown file (default: plugins-coverage.md in the repo root)",
	)
	parser.add_argument(
		"--rerun",
		action="store_true",
		help="run tests even if per-plugin coverage data already exists",
	)
	args = parser.parse_args()

	dataDir = Path(args.data_dir).resolve()
	outputFile = Path(args.output).resolve()
	dataDir.mkdir(parents=True, exist_ok=True)

	Glossary.init(usePluginsJson=False, skipDisabledPlugins=False)
	rows, exitCode = collectRows(dataDir, args.rerun)
	outputFile.write_text(renderMarkdown(rows), encoding="utf-8")
	print(f"Wrote {outputFile}")
	return exitCode


if __name__ == "__main__":
	raise SystemExit(main())
