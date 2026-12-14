Configuration Parameters
------------------------

.. list-table::
   :header-rows: 1

   * - Name
     - Command Flags
     - Type
     - Default
     - Comment
   * - ``log_time``
     - | ``--log-time``
       | ``--no-log-time``
     - bool
     - ``false``
     - Show date and time in logs
   * - ``cleanup``
     - | ``--cleanup``
       | ``--no-cleanup``
     - bool
     - ``true``
     - Cleanup cache or temporary files after conversion
   * - ``auto_sqlite``
     -
     - bool
     - ``true``
     - Auto-enable ``--sqlite`` to limit RAM usage when sorting
       is needed. Can override with ``--no-sqlite``
   * - ``resources``
     - | ``--resources``
       | ``--no-resources``
     - bool
     - ``true``
     - Use resources (images, audio, css, etc)
   * - ``save_info_json``
     - ``--info``
     - bool
     - ``false``
     - Save .info file alongside output file(s)
   * - ``lower``
     - | ``--lower``
       | ``--no-lower``
     - bool
     - ``false``
     - Lowercase term(s)
   * - ``utf8_check``
     - | ``--utf8-check``
       | ``--no-utf8-check``
     - bool
     - ``false``
     - Fix Unicode in term(s) and definition
   * - ``rtl``
     - ``--rtl``
     - bool
     - ``false``
     - Make definition right-to-left
   * - ``remove_html``
     - ``--remove-html``
     - str
     - ``""``
     - Remove given comma-separated HTML tags (not their contents) from definition
   * - ``remove_html_all``
     - ``--remove-html-all``
     - bool
     - ``false``
     - Remove all HTML tags (not their contents) from definition
   * - ``extract_inline_html_images``
     - | ``--extract-inline-html-images``
       | ``--no-extract-inline-html-images``
     - bool
     - ``false``
     - Extract inline images (base64 and SVG) from HTML definitions
   * - ``normalize_html``
     - ``--normalize-html``
     - bool
     - ``false``
     - Normalize HTML tags in definition (WIP)
   * - ``prevent_duplicate_terms``
     - ``--prevent-duplicate-terms``
     - bool
     - ``false``
     - Rename first term of entries whose term list repeats an earlier one, e.g. word (2)
   * - ``skip_term_regex``
     - ``--skip-term-regex``
     - str
     - ``""``
     - Skip entries with any term matching regexp
   * - ``trim_arabic_diacritics``
     - ``--trim-arabic-diacritics``
     - bool
     - ``false``
     - Trim Arabic diacritics from headword (first term)
   * - ``unescape_term_links``
     - ``--unescape-term-links``
     - bool
     - ``false``
     - Unescape term/entry links
   * - ``ui.cmd.color.enable.unix``
     - ``--no-color``
     - bool
     - ``true``
     - Enable colors in Linux/Unix command line
   * - ``ui.cmd.color.enable.windows``
     - ``--no-color``
     - bool
     - ``false``
     - Enable colors in Windows command line
   * - ``ui.cmd.color.critical``
     -
     - int
     - ``196``
       |image0|
     - | Color code for critical errors in command line
       | See `term-colors.md <./term-colors.md/>`_
   * - ``ui.cmd.color.error``
     -
     - int
     - ``1``
       |image1|
     - | Color code for errors in command line
       | See `term-colors.md <./term-colors.md/>`_
   * - ``ui.cmd.color.warning``
     -
     - int
     - ``208``
       |image2|
     - | Color code for warnings in command line
       | See `term-colors.md <./term-colors.md/>`_
   * - ``ui.cmdi.prompt.indent.str``
     -
     - str
     - ``">"``
     -
   * - ``ui.cmdi.prompt.indent.color``
     -
     - int
     - ``2``
     -
   * - ``ui.cmdi.prompt.msg.color``
     -
     - int
     - ``-1``
     -
   * - ``ui.cmdi.msg.color``
     -
     - int
     - ``-1``
     -
   * - ``ui.auto_set_format``
     -
     - bool
     - ``true``
     -
   * - ``ui.slint.theme``
     -
     - str
     - ``""``
     - Slint UI: widget style/theme, empty means system default (applied on next launch)
   * - ``ui.tk.theme``
     -
     - str
     - ``""``
     - Tkinter: ttk theme, empty means system default, see https://wiki.tcl-lang.org/page/List+of+ttk+Themes
   * - ``ui.tk.progressbar.color.fill``
     -
     - str
     - ``"blue"``
     - Tkinter: progressbar fill color
   * - ``ui.tk.progressbar.color.background``
     -
     - str
     - ``"gray"``
     - Tkinter: progressbar background color
   * - ``ui.tk.progressbar.color.text``
     -
     - str
     - ``"yellow"``
     - Tkinter: progressbar text color
   * - ``ui.tk.progressbar.font``
     -
     - str
     - ``"Sans"``
     - Tkinter: progressbar text font. Example: "Sans", "Sans 15"

Configuration Files
-------------------

The default configuration values are stored in `config.toml <./../config.toml/>`_
file in source/installation directory.

The user configuration file - if exists - will override default configuration
values. The location of this file depends on the operating system:

- Linux or BSD: ``~/.config/pyglossary/config.toml``
- Mac: ``~/Library/Preferences/PyGlossary/config.toml``
- Windows: ``C:\Users\USERNAME\AppData\Roaming\PyGlossary\config.toml``
- Flatpak: ``~/.var/app/io.github.ilius.pyglossary/config/pyglossary/config.toml``
  (the host user's ``~/.config/pyglossary/config.toml`` is not used inside the sandbox)

Using as library
----------------

When you use PyGlossary as a library, neither of ``config.toml`` files are
loaded. So if you want to change the config, you should set ``glos.config``
property (which you can do only once for each instance of ``Glossary``).
For example:

.. code:: python

	glos = Glossary()
	glos.config = {
		"lower": True,
	}


.. |image0| image:: https://via.placeholder.com/20/ff0000/000000?text=+
.. |image1| image:: https://via.placeholder.com/20/aa0000/000000?text=+
.. |image2| image:: https://via.placeholder.com/20/ff8700/000000?text=+