---
description: Find a color by its name and set it with a button.
---

# find

Find a color by its everyday name, e.g. `blood red`, `lilac` or `baby blue`, when you don't know its HEX code. The bot shows up to 10 matching colors with their HEX codes. Press a numbered button to set one.

**Syntax:** `/find <name>`

`<name>` is a color name in English, Spanish or Portuguese ([examples](../main/colors.md#spanish-and-portuguese-names)). Case, spaces and accents don't matter, and small typos are fine.

**Examples:**

* `/find blood red`
* `/find lilac`
* `/find rojo oscuro`
* `/find azul marinho`

**Good to know:**

* Setting a color works like [`/set`](set.md): you confirm a preview first, and it counts toward the same [free limit](../main/voting.md).
* It searches about 1,400 names: CSS names, their Spanish and Portuguese translations, and names from the [xkcd color survey](https://xkcd.com/color/rgb/).
* To browse colors instead, use [`/colors`](colors.md).
* Cooldown: 10 seconds.
