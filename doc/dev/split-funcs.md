# Functions to split

Generated on 2026-12-06 from commit `e7647de3`, using Python AST metrics and
coverage collected from the main test suite, the UI test suite, and the
experimental module tests
(`tests/*_test.py`, `pyglossary/ui/tests/*_test.py`, and `pyglossary/exp/*/test.py`).

## Combined rankings

Merged from the top 20 functions in the cyclomatic complexity and statement
count rankings, sorted by `CC * 2 + Stmt` (descending).

| CC | Stmt | LOC | Coverage | Function |
| ---: | ---: | ---: | ---: | --- |
| 12 | 50 | 85 | 2.0% | `pyglossary/exp/appledict_bin_writer/__init__.py:391` (`write`) |
| 15 | 33 | 55 | 79.4% | `pyglossary/plugin_handler.py:276` (`detectOutputFormat`) |
| 12 | 36 | 65 | 73.0% | `pyglossary/plugins/aard2_slob/writer.py:194` (`addEntry`) |
| 12 | 32 | 54 | 2.9% | `pyglossary/plugins/tmx_plugin/reader.py:96` (`__iter__`) |
| 11 | 34 | 60 | 83.3% | `pyglossary/glossary_v2.py:983` (`_write`) |
| 10 | 36 | 61 | 63.2% | `pyglossary/ebook_base.py:461` (`write`) |
| 11 | 33 | 49 | 36.4% | `pyglossary/plugins/stardict/reader.py:516` (`parseDefiBlockCompact`) |
| 10 | 35 | 58 | 0.0% | `pyglossary/exp/edlin/reader.py:92` (`__iter__`) |
| 12 | 30 | 41 | 75.8% | `pyglossary/plugins/aard2_slob/reader.py:66` (`open`) |
| 9 | 36 | 47 | 75.7% | `pyglossary/plugins/stardict/reader.py:467` (`readSynFile`) |
| 13 | 27 | 41 | 3.4% | `pyglossary/logger.py:201` (`emit`) |
| 8 | 36 | 77 | 91.9% | `pyglossary/plugins/aard2_slob/_writer.py:67` (`__init__`) |
| 8 | 36 | 80 | 87.8% | `pyglossary/plugins/dicformids/writer.py:133` (`write`) |
| 7 | 38 | 49 | 97.4% | `pyglossary/plugin_prop.py:170` (`fromModule`) |
| 7 | 37 | 59 | 100.0% | `pyglossary/plugins/pocketbook_sdic/writer.py:128` (`_pack_blocks`) |
| 7 | 37 | 59 | 71.1% | `pyglossary/plugins/stardict_merge_syns/writer.py:60` (`_writeMultipartMergeSyns`) |
| 13 | 24 | 25 | 80.0% | `pyglossary/plugins/freedict/parser.py:629` (`_parseSenseChild`) |
| 12 | 26 | 45 | 3.8% | `pyglossary/glossary_progress.py:81` (`_byteProgressIter`) |
| 13 | 23 | 40 | 77.8% | `pyglossary/xdxf/css_js_transform.py:111` (`writeString`) |
| 12 | 25 | 65 | 100.0% | `pyglossary/glossary_v2.py:1110` (`_resolveSortParams`) |
| 12 | 25 | 40 | 96.2% | `pyglossary/plugins/freedict/layout.py:276` (`_sense_sense`) |
| 12 | 25 | 35 | 100.0% | `pyglossary/plugins/wudict_md/writer.py:118` (`write`) |
| 7 | 33 | 73 | 100.0% | `pyglossary/plugins/zim/reader.py:128` (`_iterEntry`) |
| 5 | 36 | 69 | 100.0% | `pyglossary/plugins/appledict/writer.py:329` (`write`) |

## User interface

UI functions from both rankings, merged and sorted by `CC * 2 + Stmt`
(descending).

| CC | Stmt | LOC | Coverage | Function |
| ---: | ---: | ---: | ---: | --- |
| 9 | 157 | 274 | 0.0% | `pyglossary/ui/ui_gtk3.py:1324` (`__init__`) |
| 7 | 99 | 340 | 0.0% | `pyglossary/ui/ui_tk/ui.py:106` (`__init__`) |
| 25 | 59 | 87 | 16.9% | `pyglossary/ui/ui_cmd_interactive/ui.py:717` (`printNonInteractiveCommand`) |
| 4 | 100 | 170 | 0.0% | `pyglossary/ui/ui_gtk4/mainwin.py:202` (`__init__`) |
| 19 | 59 | 132 | 100.0% | `pyglossary/ui/main.py:150` (`mainPrepare`) |
| 20 | 48 | 70 | 0.0% | `pyglossary/ui/ui_qt6/ui.py:832` (`run`) |
| 19 | 44 | 65 | 0.0% | `pyglossary/ui/ui_wx/ui.py:685` (`run`) |
| 9 | 58 | 77 | 0.0% | `pyglossary/ui/ui_qt6/ui.py:215` (`__init__`) |
| 17 | 41 | 100 | 0.0% | `pyglossary/ui/ui_tk_wizard.py:270` (`run`) |
| 7 | 61 | 103 | 0.0% | `pyglossary/ui/ui_tk_wizard.py:93` (`__init__`) |
| 17 | 40 | 86 | 0.0% | `pyglossary/ui/ui_tk/ui.py:728` (`run`) |
| 15 | 44 | 78 | 2.1% | `pyglossary/ui/ui_cmd_interactive/ui.py:314` (`askReadOptions`) |
| 15 | 44 | 80 | 2.1% | `pyglossary/ui/ui_cmd_interactive/ui.py:394` (`askWriteOptions`) |
| 20 | 33 | 57 | 2.6% | `pyglossary/ui/ui_cmd_interactive/ui.py:810` (`main`) |
| 15 | 43 | 75 | 91.3% | `pyglossary/ui/ui_cmd.py:254` (`run`) |
| 14 | 44 | 52 | 0.0% | `pyglossary/ui/ui_web/websocket_handler.py:380` (`read_next_message`) |
| 13 | 44 | 108 | 0.0% | `pyglossary/ui/ui_web/websocket_main.py:204` (`handle_list_dir_request`) |
| 10 | 49 | 282 | 0.0% | `pyglossary/ui/tools/diff_glossary.py:70` (`diffGlossary`) |
| 9 | 51 | 64 | 0.0% | `pyglossary/ui/ui_slint/ui.py:67` (`__init__`) |
| 9 | 51 | 68 | 0.0% | `pyglossary/ui/ui_wx/ui.py:96` (`__init__`) |
| 14 | 40 | 70 | 0.0% | `pyglossary/ui/ui_qt6/ui.py:512` (`_browse_input`) |
| 12 | 44 | 73 | 0.0% | `pyglossary/ui/ui_wx/ui.py:1004` (`convert`) |
| 15 | 33 | 56 | 35.3% | `pyglossary/ui/runner.py:166` (`getRunner`) |
| 13 | 37 | 47 | 2.4% | `pyglossary/ui/terminal_theme.py:118` (`_query_osc11_rgb`) |
| 16 | 29 | 49 | 0.0% | `pyglossary/ui/ui_slint/ui.py:449` (`run`) |
| 15 | 31 | 42 | 0.0% | `pyglossary/ui/tools/diff_glossary.py:296` (`run`) |
| 2 | 55 | 79 | 0.0% | `pyglossary/ui/ui_wx/general_options.py:35` (`__init__`) |
| 14 | 30 | 53 | 0.0% | `pyglossary/ui/ui_web/ui_controller.py:110` (`start_convert_job`) |
| 15 | 26 | 46 | 0.0% | `pyglossary/ui/ui_gtk4/mainwin.py:471` (`run`) |
| 14 | 28 | 49 | 0.0% | `pyglossary/ui/ui_gtk3.py:1666` (`run`) |
| 4 | 46 | 329 | 100.0% | `pyglossary/ui/argparse_main.py:26` (`defineFlags`) |
| 4 | 44 | 56 | 0.0% | `pyglossary/ui/ui_wx/format_widgets.py:353` (`__init__`) |

## Method

- **CC** (cyclomatic complexity): 1 + decision points (`if`/`elif`, conditional
  expressions, `for`, `while`, `except`, `assert`, boolean operands,
  comprehensions, `match` cases). Nested functions and classes are measured
  separately and not counted toward the enclosing function.
- **LOC**: inclusive physical line span of the function definition.
- **Statements**: number of AST statement nodes in the function body,
  excluding bodies of nested functions/classes.
- **Coverage**: executed executable statement lines divided by total
  executable statement lines in the function. `n/a` means the module was not
  imported by the test runs; `0.0%` means the module was imported but none of
  the function's statements ran.
- Excluded: vendored `pyglossary/plugin_lib/`, test modules (`test.py`,
  `*_test.py`) and `pyglossary/ui/tests/`.
- Candidate targets are ranked by `CC * 2 + Stmt`.
- UI functions are collected in their own table, merging the top 20 entries
  from both rankings.
