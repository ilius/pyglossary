import os
import subprocess
import sys


def main() -> None:
	default_ui = os.getenv("DEFAULT_UI", "tk")
	app_name = os.getenv("APPNAME", "main")
	dist_dir = os.getenv("DIST_DIR", "dist.nuitka")

	print(f"DIST_DIR: {dist_dir}")
	print(f"APPNAME: {app_name}")
	print(f"DEFAULT_UI: {default_ui}")

	if default_ui == "wx":
		ui_opts = [
			"--include-package=wx",
			"--include-module=wx._xml",
			"--nofollow-import-to=pyglossary.ui.ui_tk",
			"--nofollow-import-to=pyglossary.ui.ui_tk_wizard",
			"--nofollow-import-to=pyglossary.ui.ui_slint",
			"--nofollow-import-to=slint",
		]
	elif default_ui == "slint":
		ui_opts = [
			"--include-package=slint",
			"--include-package-data=slint",
			"--nofollow-import-to=pyglossary.ui.ui_tk",
			"--nofollow-import-to=pyglossary.ui.ui_tk_wizard",
			"--nofollow-import-to=pyglossary.ui.ui_wx",
			"--nofollow-import-to=tkinter",
			"--nofollow-import-to=tkinterdnd2",
			"--nofollow-import-to=wx",
		]
	elif default_ui in {"qt", "qt6"}:
		ui_opts = [
			"--enable-plugin=pyside6",
			"--nofollow-import-to=pyglossary.ui.ui_tk",
			"--nofollow-import-to=pyglossary.ui.ui_tk_wizard",
			"--nofollow-import-to=pyglossary.ui.ui_wx",
			"--nofollow-import-to=pyglossary.ui.ui_slint",
			"--nofollow-import-to=tkinter",
			"--nofollow-import-to=tkinterdnd2",
			"--nofollow-import-to=wx",
			"--nofollow-import-to=slint",
		]
	else:
		ui_opts = [
			"--enable-plugin=tk-inter",
			"--include-module=tkinter",
			"--nofollow-import-to=pyglossary.ui.ui_wx",
			"--nofollow-import-to=pyglossary.ui.ui_slint",
			"--nofollow-import-to=wx",
			"--nofollow-import-to=slint",
		]

	qt_exclude_opts = (
		[]
		if default_ui in {"qt", "qt6"}
		else ["--nofollow-import-to=pyglossary.ui.ui_qt6"]
	)

	cmd = [
		sys.executable,
		"-m",
		"nuitka",
		"--standalone",
		"--assume-yes-for-downloads",
		"--plugin-enable=dll-files",
		"--plugin-enable=anti-bloat",
		"--follow-imports",
		"--python-flag=no_docstrings,no_asserts",
		"--lto=yes",
		"--no-pyi-file",
		"--windows-console-mode=disable",
		"--windows-icon-from-ico=res/pyglossary.ico",
		*ui_opts,
		"--include-package=pyglossary",
		"--include-module=lzo",
		"--include-module=pymorphy3",
		"--include-module=_json",
		"--include-module=lxml",
		"--include-module=polib",
		"--include-module=bs4",
		"--include-module=html5lib",
		"--include-module=icu",
		"--include-module=colorize_pinyin",
		"--include-package-data=pyglossary",
		# dev-only files inside the package (notes, screenshots, tool caches);
		# Nuitka fnmatch-es the target path, so "*" also spans "/"
		"--noinclude-data-files=pyglossary/*.md",
		"--noinclude-data-files=pyglossary/*.sh",
		"--noinclude-data-files=pyglossary/*.DS_Store",
		"--noinclude-data-files=pyglossary/*/.ruff_cache/*",
		"--noinclude-data-files=pyglossary/*.cover*",
		"--noinclude-data-files=pyglossary/ui/ui_slint/*.png",
		"--include-data-files=about=about",
		"--include-data-files=_license-dialog=_license-dialog",
		"--include-data-files=_license-dialog=license-dialog",
		"--noinclude-pytest-mode=nofollow",
		"--noinclude-setuptools-mode=nofollow",
		"--nofollow-import-to=pyglossary.ui.ui_gtk",
		"--nofollow-import-to=pyglossary.ui.ui_gtk4",
		*qt_exclude_opts,
		"--nofollow-import-to=gi",
		"--nofollow-import-to=gtk",
		"--nofollow-import-to=pyqt4",
		"--nofollow-import-to=pyqt5",
		"--nofollow-import-to=pyqt6",
		"--nofollow-import-to=tests",
		"--nofollow-import-to=*.tests",
		"--plugin-disable=pyqt5",
		f"{app_name}.py",
		f"--output-dir={dist_dir}",
		f"--output-filename={app_name}.exe",
	]
	subprocess.check_call(cmd)


if __name__ == "__main__":
	main()
