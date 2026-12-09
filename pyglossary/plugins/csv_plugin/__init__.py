#
# Copyright © 2013-2019 Saeed Rasooli <saeed.gnu@gmail.com> (ilius)
# This file is part of PyGlossary project, https://github.com/ilius/pyglossary
#
# This program is a free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 3, or (at your option)
# any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License along
# with this program. Or on Debian systems, from /usr/share/common-licenses/GPL
# If not, see <http://www.gnu.org/licenses/gpl.txt>.

"""
PyGlossary CSV format plugin.

Comma-separated glossary tables in ``.csv`` files with configurable delimiters
and encodings. Registers ``Reader`` and ``Writer`` for tabular interchange and
spreadsheet-friendly round-trips.
"""

from __future__ import annotations

import csv
from typing import TYPE_CHECKING

from pyglossary.option import (
	BoolOption,
	EncodingOption,
	NewlineOption,
	StrOption,
)

from .reader import Reader
from .writer import Writer

if TYPE_CHECKING:
	from pyglossary.option import (
		Option,
	)

__all__ = [
	"Reader",
	"Writer",
	"description",
	"enable",
	"extensionCreate",
	"extensions",
	"kind",
	"lname",
	"name",
	"optionsProp",
	"singleFile",
	"website",
	"wiki",
]

enable = True
lname = "csv"
name = "Csv"
description = "CSV (.csv)"
extensions = (".csv",)
extensionCreate = ".csv"
singleFile = True
kind = "text"
wiki = "https://en.wikipedia.org/wiki/Comma-separated_values"
website = None
relatedFormats: list[str] = ["Tabfile"]

optionsProp: dict[str, Option] = {
	"encoding": EncodingOption(),
	"newline": NewlineOption(),
	"resources": BoolOption(
		comment="Enable resources / data files",
	),
	"delimiter": StrOption(
		customValue=True,
		values=[",", ";", "@"],
		comment="Column delimiter",
	),
	"add_defi_format": BoolOption(
		comment="enable defiFormat column (m/h/x)",
	),
	"defi_format": BoolOption(
		comment="enable defiFormat column (m/h/x)",
	),
	"enable_info": BoolOption(
		comment="Enable glossary info / metedata",
	),
	"term_title": BoolOption(
		comment="add headwords title to beginning of definition",
	),
}

docTail = """### Encoding

The file is decoded with the `encoding` read option (default `utf-8`).
A byte order mark (BOM) at the beginning of the file is ignored.

### Columns / file structure

Our supported CSV files consists of these columns:

- Main term (headword)
- Definition / translation / article
- Definition format (`m`/`h`/`x`/`b`, with `defi_format`/`add_defi_format`)
- Comma-separated alternative terms (optional) (needs to be quoted for multiple terms)

Inside the alternative terms column, a comma is escaped as `\\,` and a
backslash as `\\\\`. Any other backslash is kept as-is.

For example, with default `delimiter=","`, a line would like like:

```csv
word,translation,"inflection1,inflection2,inflection3"
word,translation,"term\\,with\\,commas,normal"
```

Here is a simple script that creates such CSV file (without pyglossary library):
[doc/format-desc/csv-create.py](./doc/format-desc/csv-create.py)"""

csv.field_size_limit(0x7FFFFFFF)
