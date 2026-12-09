#!/usr/bin/env python3
"""
Create a Flathub release update for PyGlossary.

The script works on the Flatpak repository at ``~/io.github.ilius.pyglossary``
and uses PyGlossary's own git tags to find missing releases.
"""

from __future__ import annotations

import re
import subprocess
import sys
import urllib.parse
import webbrowser
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLATPAK_REPO = Path.home() / "io.github.ilius.pyglossary"
MANIFEST = "io.github.ilius.pyglossary.yml"
METAINFO = "io.github.ilius.pyglossary.metainfo.xml"
FIRST_VERSION = (5, 0, 0)
VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
RELEASE_RE = re.compile(r'^\s*<release\s+version="([^"]+)"')


def run_git(repo, *args, check=True):
	result = subprocess.run(
		["git", "-C", str(repo), *args],
		check=False,
		text=True,
		capture_output=True,
	)
	if check and result.returncode != 0:
		detail = result.stderr.strip() or result.stdout.strip()
		raise SystemExit(f"git {' '.join(args)} failed:\n{detail}")
	return result


def parse_version(value):
	match = VERSION_RE.match(value)
	if not match:
		return None
	return tuple(int(part) for part in match.groups())


def pyglossary_releases():
	output = run_git(
		ROOT,
		"for-each-ref",
		"--format=%(refname:short)\t%(taggerdate:short)\t%(creatordate:short)",
		"refs/tags",
	).stdout
	releases = {}
	for line in output.splitlines():
		tag, tagger_date, creator_date = line.split("\t")
		version = parse_version(tag)
		if version is None or version < FIRST_VERSION or version[0] >= 1000:
			continue
		releases[version] = (tag, tagger_date or creator_date)
	return releases


def release_commit(tag):
	return run_git(ROOT, "rev-list", "-n", "1", tag).stdout.strip()


def insert_release(text, version, date):
	lines = text.splitlines(keepends=True)
	start = end = None
	for index, line in enumerate(lines):
		if start is None and re.match(r"^\s*<releases>\s*$", line):
			start = index
		elif start is not None and re.match(r"^\s*</releases>\s*$", line):
			end = index
			break
	if start is None or end is None:
		raise SystemExit(f"no <releases> element found in {METAINFO}")

	new_version = parse_version(version)
	insert_at = end
	for index in range(start + 1, end):
		match = RELEASE_RE.match(lines[index])
		if not match:
			continue
		other = parse_version(match.group(1))
		if other is not None and other < new_version:
			insert_at = index
			break

	entry = [
		f'    <release version="{version}" date="{date}">\n',
		"      <description></description>\n",
		"    </release>\n",
	]
	lines[insert_at:insert_at] = entry
	return "".join(lines)


def update_manifest(text, tag, commit):
	lines = text.splitlines(keepends=True)
	url_re = re.compile(r"^\s*url:\s*https://github\.com/ilius/pyglossary\.git\s*$")
	start = next((i for i, line in enumerate(lines) if url_re.match(line)), None)
	if start is None:
		raise SystemExit(f"pyglossary source not found in {MANIFEST}")

	changed = False
	for index in range(start + 1, min(start + 8, len(lines))):
		match = re.match(r"^(\s*)tag:\s*(\S+)\s*$", lines[index])
		if match and match.group(2) != tag:
			lines[index] = f"{match.group(1)}tag: {tag}\n"
			changed = True
		match = re.match(r"^(\s*)commit:\s*(\S+)\s*$", lines[index])
		if match and match.group(2) != commit:
			lines[index] = f"{match.group(1)}commit: {commit}\n"
			changed = True
	return "".join(lines), changed


def stash_changes():
	status = run_git(FLATPAK_REPO, "status", "--porcelain").stdout.strip()
	if not status:
		return
	run_git(
		FLATPAK_REPO,
		"stash",
		"push",
		"--include-untracked",
		"-m",
		"flatpak-release.py: auto-stash before release",
	)
	print(
		"WARNING: stashed uncommitted changes in "
		f"{FLATPAK_REPO} (restore with: git stash pop)",
		file=sys.stderr,
	)


def pull_master():
	run_git(FLATPAK_REPO, "checkout", "master")
	run_git(FLATPAK_REPO, "pull", "--ff-only", "origin", "master")


def branch_exists(branch):
	result = run_git(
		FLATPAK_REPO,
		"show-ref",
		"--verify",
		"--quiet",
		f"refs/heads/{branch}",
		check=False,
	)
	return result.returncode == 0


def rename_existing_branch(branch):
	if not branch_exists(branch):
		return
	timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
	new_branch = f"{branch}-old-{timestamp}"
	run_git(FLATPAK_REPO, "branch", "-m", branch, new_branch)
	print(f"renamed existing branch {branch!r} to {new_branch!r}")


def remote_base_url(remote):
	url = run_git(FLATPAK_REPO, "remote", "get-url", remote).stdout.strip()
	match = re.match(r"^git@([^:]+):(.+?)(?:\.git)?$", url)
	if match:
		host, path = match.groups()
		return f"https://{host}/{path}"
	match = re.match(r"^ssh://git@([^/]+)/(.+?)(?:\.git)?$", url)
	if match:
		host, path = match.groups()
		return f"https://{host}/{path}"
	match = re.match(r"^https?://([^/]+)/(.+?)(?:\.git)?$", url)
	if match:
		host, path = match.groups()
		return f"https://{host}/{path}"
	raise SystemExit(f"could not derive a web URL from remote {remote!r}: {url}")


def open_pull_request(remote, branch):
	base = remote_base_url(remote)
	url = f"{base}/pull/new/{urllib.parse.quote(branch, safe='')}"
	try:
		opened = webbrowser.open(url)
	except Exception:
		opened = False
	if not opened:
		print(f"open this URL to create the pull request: {url}")


def main():
	stash_changes()
	pull_master()

	releases = pyglossary_releases()
	if not releases:
		raise SystemExit("no PyGlossary release tags found")

	metainfo_path = FLATPAK_REPO / METAINFO
	manifest_path = FLATPAK_REPO / MANIFEST
	metainfo_text = metainfo_path.read_text()
	manifest_text = manifest_path.read_text()

	existing = {
		match.group(1)
		for match in re.finditer(r'<release\s+version="([^"]+)"', metainfo_text)
	}
	missing = [
		(tag, date)
		for version, (tag, date) in sorted(releases.items(), reverse=True)
		if tag not in existing
	]
	for tag, date in missing:
		metainfo_text = insert_release(metainfo_text, tag, date)

	latest_version = max(releases)
	latest_tag = releases[latest_version][0]
	latest_commit = release_commit(latest_tag)
	manifest_text, manifest_changed = update_manifest(
		manifest_text,
		latest_tag,
		latest_commit,
	)
	metainfo_changed = bool(missing)

	if not manifest_changed and not metainfo_changed:
		print(f"already up to date at {latest_tag}")
		return 0

	branch = f"release-{latest_tag}"
	rename_existing_branch(branch)
	run_git(FLATPAK_REPO, "checkout", "-b", branch, "master")
	manifest_path.write_text(manifest_text)
	metainfo_path.write_text(metainfo_text)
	run_git(FLATPAK_REPO, "add", MANIFEST, METAINFO)
	run_git(FLATPAK_REPO, "commit", "-m", f"Release {latest_tag}")

	print(run_git(FLATPAK_REPO, "show").stdout)
	answer = input(f"Push branch {branch!r} to origin? [y/N] ").strip().lower()
	if answer not in {"y", "yes"}:
		print("not pushing; the commit is left on the new branch")
		return 1

	run_git(FLATPAK_REPO, "push", "-u", "origin", branch)
	open_pull_request("origin", branch)
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
