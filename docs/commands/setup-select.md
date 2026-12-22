---
description: Set up the server palette of colors and gradients for /select.
---

# setup select

{% hint style="warning" %}
Administrators only.
{% endhint %}

Set up the server palette: colors and gradients members can pick with [`/select`](select.md). Up to 10 positions.

**Syntax:** `/setup select`

**How to use:**

1. Run `/setup select`. The panel shows the current palette.
2. Press **Create server palette** (first time) or **Add or edit a color**.
3. Enter the position (1–10) and the color. Fill in the second color to make a gradient. Leave the color empty to clear that position.

**Good to know:**

* Colors can be HEX, CSS names or rgb/hsl/cmyk ([color formats](../main/colors.md#color-formats)), or a preset name like `sunset` or `holographic` (see [`/colors`](colors.md)). `random` and `@user` don't work here.
* Gradients work only on servers with Server Boost. Members don't need to vote for them.
* Set [`/setup toprole`](setup-toprole.md) too, so other colored roles don't cover the colors.

***

## Bot response

<figure><img src="../.gitbook/assets/image (82).png" alt="Server palette panel"><figcaption></figcaption></figure>

<div align="left"><figure><img src="../.gitbook/assets/image (9).png" alt="Edit color form"><figcaption></figcaption></figure></div>
