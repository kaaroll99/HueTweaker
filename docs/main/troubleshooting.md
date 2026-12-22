---
description: Common problems and how to fix them.
---

# Troubleshooting

## My color doesn't show

Discord shows the color of your **highest colored role**. If another colored role is above your HueTweaker role, you see that color instead.

When this happens, the bot says so under the result and names the role that covers the color. An admin can fix it:

1. Run [`/setup toprole auto`](../commands/setup-toprole.md). Color roles move as high as the bot can reach.
2. If some colored roles are still above them, move the **HueTweaker** role higher in **Server Settings → Roles** and run `/setup toprole auto` again.

<div align="left"><figure><img src="../.gitbook/assets/troubleshooting-color-covered.png" alt="A colored role above the color roles covers members' colors" width="600"><figcaption></figcaption></figure></div>

## "The bot does not have permissions to perform this operation"

The bot needs the **Manage Roles** permission and can only manage roles **below its own highest role**. In **Server Settings → Roles**, turn that permission on and drag the **HueTweaker** role above the color roles, then try again.

<div align="left"><figure><img src="../.gitbook/assets/troubleshooting-bot-too-low.png" alt="A color role above the bot's role can't be changed by the bot" width="600"><figcaption></figcaption></figure></div>

## "This server has reached Discord's limit of 250 roles"

Each member with a color has their own role, and Discord allows at most 250 roles per server. Delete unused roles, or remove all color roles with [`/force purge`](../commands/force-purge.md).

## I can't change my color anymore

Without a vote you can set a new color **2 times per 30 minutes** (no limit during the first 12 hours after the bot joins a server). The bot shows when your next free change is available. [Voting on top.gg](voting.md) removes the limit for 12 hours.

## Gradients or holographic don't work

Gradients, presets and holographic need two things:

* **Server Boost.** Gradient role colors are a Discord boost perk. Without it, voting doesn't help.
* **A top.gg vote** from you. See [Voting](voting.md).

## "Incorrect color format"

* Check the [color formats](colors.md#color-formats).
* If you only know the color's name, e.g. `blood red`, use [`/find`](../commands/find.md).
* Gradient presets like `sunset` don't work in [`/check`](../commands/check.md) and [`/harmony`](../commands/harmony.md).

## "This member has no HueTweaker color"

You can copy or check only a color set with HueTweaker. A color that comes from another role doesn't count.

## I don't see the bot's commands

An admin may have limited them to certain roles or channels. See [Restricting commands](permissions.md).

## Still stuck?

Ask on the [support server](https://discord.gg/tYdK4pD6ks).
