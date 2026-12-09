#!/usr/bin/env python3

"""Generate a Debian changelog pointing at the installed upstream release notes."""

from __future__ import annotations

import argparse
import re
import subprocess
from datetime import datetime
from email.utils import format_datetime
from pathlib import Path

SOURCE_PACKAGE = "pyglossary"
BASELINE_VERSION = (5, 6, 0)
MAINTAINER = "Saeed Rasooli <saeed.gnu@gmail.com>"
VERSION_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


def git(repo: Path, *args: str) -> str:
	return subprocess.run(
		["git", "-C", str(repo), *args],
		check=True,
		capture_output=True,
		text=True,
	).stdout.strip()


def get_distribution() -> str:
	try:
		lines = Path("/etc/os-release").read_text(encoding="utf-8").splitlines()
	except OSError:
		return "unstable"
	for line in lines:
		if line.startswith("VERSION_CODENAME="):
			return line.split("=", 1)[1].strip().strip('"')
	return "unstable"


def get_versions(repo: Path) -> list[tuple[tuple[int, int, int], str]]:
	versions = []
	for tag in git(repo, "tag", "--list").splitlines():
		match = VERSION_RE.match(tag)
		if match is None:
			continue
		version = tuple(int(part) for part in match.groups())
		# Skip date-like tags such as "2016.3.18".
		if version[0] >= 100 or version < BASELINE_VERSION:
			continue
		versions.append((version, tag))
	versions.sort(reverse=True)
	return versions


def get_date(repo: Path, tag: str) -> str:
	iso_date = git(repo, "log", "-1", "--format=%aI", tag)
	return format_datetime(datetime.fromisoformat(iso_date))


def release_notes_path(repo: Path, version: str) -> str:
	installed_dir = f"/usr/share/doc/{SOURCE_PACKAGE}/releases"
	if (repo / "doc" / "releases" / f"{version}.md").is_file():
		return f"{installed_dir}/{version}.md"
	return f"{installed_dir}/"


def build_changelog(repo: Path, distribution: str) -> str:
	entries = []
	for version_tuple, tag in get_versions(repo):
		version = ".".join(str(part) for part in version_tuple)
		entries.append(
			f"{SOURCE_PACKAGE} ({version}) {distribution}; urgency=medium\n"
			f"\n"
			f"  * Upstream release notes: {release_notes_path(repo, version)}\n"
			f"\n"
			f" -- {MAINTAINER}  {get_date(repo, tag)}\n",
		)
	return "\n".join(entries)


def main() -> int:
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--repo", type=Path, default=Path())
	parser.add_argument("--output", type=Path, default=Path("debian/changelog"))
	parser.add_argument("--distribution", default=None)
	args = parser.parse_args()

	distribution = args.distribution or get_distribution()
	changelog = build_changelog(args.repo, distribution)
	if not changelog:
		raise SystemExit("No version tags >= 5.6.0 found")
	args.output.write_text(changelog, encoding="utf-8")
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
