## Tkinter installation

- Debian/Ubuntu: `apt-get install python3-tk`
- openSUSE: `zypper install python3-tk`
- Fedora: `yum install python3-tkinter`
- Mac OS X: `brew install tcl-tk python-tk`
- Nix / NixOS: `nix-shell -p python38Packages.tkinter`

## Tk theme

Set `ui.tk.theme` in `config.toml` to a name from `ttk.Style().theme_names()`
to override the default ttk theme, for example:

```toml
[ui.tk]
theme = "clam"
```

An empty value uses the system default.

See [this page](https://wiki.tcl-lang.org/page/List+of+ttk+Themes) for a complete list of built-in and external themes.

To see the existing themes on your system, run

```sh
python3 -c 'import tkinter.ttk as ttk;print(ttk.Style().theme_names())'
```
