#!/usr/bin/python3

import sys

from pyglossary.glossary_v2 import Glossary


def hasBar(entry) -> bool:
	return "|" in entry.s_term


Glossary.init(
	# usePluginsJson=False,
)

glos = Glossary()
glos.directRead(sys.argv[1])
for entry in glos:
	if entry.isData():
		continue
	if hasBar(entry):
		print(f"+++ {entry.l_term!r} -> {entry.defi[:60]}")
