# Color name dictionaries

Each file maps a color name to its HEX code. `/find` searches all of them (`utils/color_names.py`).

| File | Source | License |
| --- | --- | --- |
| `css-color-names.json` | CSS Color Module, the only names with an official standard (English only) | |
| `color-names-es.json` | [KDE](https://invent.kde.org/frameworks/kdelibs4support/-/tree/kf5/po) Spanish team, then [GNOME Orca](https://gitlab.gnome.org/GNOME/orca/-/tree/main/po) `es` | LGPL |
| `color-names-pt.json` | KDE `pt_BR`, then GNOME Orca `pt_BR` and `pt` | LGPL |
| `color-names-xkcd.json` | [xkcd color survey](https://xkcd.com/color/rgb.txt), without 27 vulgar names and without names already in the other files, so one name means one color | CC0 |

W3C does not translate CSS color names. KDE and Orca are the closest to an official translation: their localization teams translated this same list of names.

Added or changed by hand in the `es` and `pt` files:

* Names missing from those translations: `gris`, `plata`, `carmesí`, `verde azulado`, `morado`, `dorado`, `púrpura rebecca` / `roxo rebecca`...
* Everyday names, with the HEX code of the matching xkcd color: `vino` / `vinho`, `lila` / `lilás`, `azul bebé` / `azul bebê`, and the pastel and neon colors.
* `pt`: names that pointed to a different color than people expect. `azul celeste` is sky blue (was the nearly white `azure`, now `azur` as in KDE `pt`), `azul bebê` is baby blue (was `aliceblue`), `dourado` is gold (was `goldenrod`), `castanho` is brown (was `maroon`), `azul ardósia` is `slateblue` (was `darkslateblue`), `hortelã` is mint (was `mintcream`). `verde-primitivo` (lemon yellow), `verde mel`, `cor de mel` and `naval` are left out.
