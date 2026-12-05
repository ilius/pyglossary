#!/usr/bin/env python3

import os
from pathlib import Path

main_script, app_name = os.getenv("MAIN_SCRIPT"), os.getenv("APPNAME")
default_ui = os.getenv("DEFAULT_UI", "tk")

if not (main_script and app_name):
	raise SystemExit("Missing env vars")

# Nuitka names the executable after the entry script, so copy main.py to
# <app_name>.py to give the built application the intended name.
Path(f"{app_name}.py").write_bytes(Path(main_script).read_bytes())

# Remove the empty repository-root __init__.py so the copied entry script is
# compiled as a top-level script instead of part of a package.
Path("__init__.py").unlink(missing_ok=True)

# Bundle a specific UI, so force it as the default instead of "auto", which
# might select an unavailable toolkit at startup.
arg_main = Path("pyglossary/ui/argparse_main.py")
arg_main.write_text(
	arg_main.read_text(encoding="utf-8").replace(
		'default="auto"', f'default="{default_ui}"'
	),
	encoding="utf-8",
)
