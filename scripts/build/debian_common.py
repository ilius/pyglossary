#!/usr/bin/env python3
"""
Shared logic for building PyGlossary ``.deb`` packages locally.

The shared packaging metadata lives in ``pkg/debian/`` and the UI-specific
overrides in ``pkg/debian-<ui>/``.  This module copies the source tree into a
temporary directory, generates the Debian changelog from the Git tags, runs
``dpkg-buildpackage`` there and copies the resulting ``.deb`` file to the
requested output directory.  Building outside the checkout keeps Debian's
generated files out of ``pkg/``.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

__all__ = ["main"]

ROOT_DIR = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = ROOT_DIR / "scripts"

# Files and directories installed by pkg/debian/rules.
SOURCE_ITEMS = (
	"pyglossary",
	"about",
	"AUTHORS",
	"_license-dialog",
	"config.toml",
	"help",
	"LICENSE",
	"plugins-meta",
	"res",
	"doc",
	"README.md",
)

BUILD_PACKAGES = (
	"build-essential",
	"debhelper",
	"dh-python",
	"dpkg-dev",
	"fakeroot",
	"python3",
	"python3-all",
)

REQUIRED_TOOLS = (
	"dpkg-buildpackage",
	"dpkg-deb",
	"fakeroot",
	"dh",
	"python3",
)


def run(command: list[str | Path], *, cwd: Path | None = None) -> None:
	args = [str(part) for part in command]
	print("+", " ".join(args), flush=True)
	subprocess.run(args, cwd=cwd, check=True)


def is_debian_based() -> bool:
	return Path("/etc/debian_version").is_file()


def missing_tools() -> list[str]:
	return [name for name in REQUIRED_TOOLS if shutil.which(name) is None]


def install_packages() -> None:
	if shutil.which("apt-get") is None:
		raise SystemExit("apt-get is not available; install build dependencies manually")
	command = ["apt-get", "install", "-y", "--no-install-recommends", *BUILD_PACKAGES]
	if os.geteuid() != 0:
		if shutil.which("sudo") is None:
			raise SystemExit("run as root or install sudo to use --install-deps")
		command.insert(0, "sudo")
	run(["apt-get", "update"] if os.geteuid() == 0 else ["sudo", "apt-get", "update"])
	run(command)


def remove_ignored_files(src_dir: Path) -> None:
	"""Drop files that Git ignores (for example ``doc/releases/dev.md``)."""
	result = subprocess.run(
		[
			"git",
			"-C",
			str(ROOT_DIR),
			"ls-files",
			"--others",
			"--ignored",
			"--exclude-standard",
			"--",
			*SOURCE_ITEMS,
		],
		check=True,
		capture_output=True,
		text=True,
	)
	for line in result.stdout.splitlines():
		path = src_dir / line
		if path.is_dir():
			shutil.rmtree(path)
		elif path.exists() or path.is_symlink():
			path.unlink()


def prepare_source(build_dir: Path, ui: str) -> Path:
	src_dir = build_dir / "src"
	src_dir.mkdir()
	for item in SOURCE_ITEMS:
		src = ROOT_DIR / item
		if not src.exists():
			raise SystemExit(f"missing source item: {src}")
		dst = src_dir / item
		if src.is_dir():
			shutil.copytree(src, dst, symlinks=True)
		else:
			shutil.copy2(src, dst)

	remove_ignored_files(src_dir)

	shared_dir = ROOT_DIR / "pkg" / "debian"
	packaging_dir = ROOT_DIR / "pkg" / f"debian-{ui}"
	for path in (shared_dir, packaging_dir):
		if not path.is_dir():
			raise SystemExit(f"missing packaging directory: {path}")
	shutil.copytree(shared_dir, src_dir / "debian", symlinks=True)
	shutil.copytree(
		packaging_dir,
		src_dir / "debian",
		symlinks=True,
		dirs_exist_ok=True,
	)

	# The Debian rules install the shared desktop file from pkg/.
	desktop_dir = src_dir / "pkg"
	desktop_dir.mkdir()
	shutil.copy2(ROOT_DIR / "pkg" / "pyglossary.desktop", desktop_dir)
	return src_dir


def generate_changelog(src_dir: Path) -> None:
	run(
		[
			sys.executable,
			SCRIPTS_DIR / "ci" / "gen-debian-changelog.py",
			"--repo",
			ROOT_DIR,
			"--output",
			src_dir / "debian" / "changelog",
		],
	)


def find_deb(build_dir: Path) -> Path:
	debs = sorted(build_dir.glob("*.deb"))
	if len(debs) != 1:
		raise SystemExit(f"expected one .deb in {build_dir}, found {len(debs)}")
	return debs[0]


def build_deb(ui: str, output_dir: Path, *, keep_build_dir: bool = False) -> Path:
	build_dir = Path(tempfile.mkdtemp(prefix=f"pyglossary-debian-{ui}-"))
	keep = keep_build_dir
	try:
		try:
			src_dir = prepare_source(build_dir, ui)
			generate_changelog(src_dir)
			run(["dpkg-buildpackage", "-us", "-uc", "-b"], cwd=src_dir)
			deb = find_deb(build_dir)
		except BaseException:
			keep = True
			raise

		output_dir.mkdir(parents=True, exist_ok=True)
		destination = output_dir / deb.name
		shutil.copy2(deb, destination)
		return destination
	finally:
		if keep:
			print(f"build directory kept at {build_dir}", file=sys.stderr)
		else:
			shutil.rmtree(build_dir, ignore_errors=True)


def main(ui: str) -> int:
	parser = argparse.ArgumentParser(
		description=f"Build the PyGlossary {ui} .deb package locally.",
	)
	parser.add_argument(
		"-o",
		"--output-dir",
		type=Path,
		default=ROOT_DIR / "dist",
		help="directory to write the .deb file (default: dist/)",
	)
	parser.add_argument(
		"--install-deps",
		action="store_true",
		help="install the required Debian build packages with apt-get",
	)
	parser.add_argument(
		"--keep-build-dir",
		action="store_true",
		help="keep the temporary build directory for inspection",
	)
	args = parser.parse_args()

	if not is_debian_based():
		raise SystemExit("this script requires a Debian-based Linux distribution")

	if args.install_deps:
		install_packages()

	missing = missing_tools()
	if missing:
		print(f"missing required build tools: {', '.join(missing)}", file=sys.stderr)
		packages = " ".join(BUILD_PACKAGES)
		print(
			"install them with:\n"
			f"  sudo apt-get install -y --no-install-recommends {packages}\n"
			"or rerun this script with --install-deps",
			file=sys.stderr,
		)
		return 1

	deb = build_deb(
		ui,
		args.output_dir.expanduser().resolve(),
		keep_build_dir=args.keep_build_dir,
	)
	print(f"built {deb}")
	return 0
