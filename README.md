# Three Stones

An ASCII lock screen for [Omarchy](https://omarchy.org). Two pillars and a lintel frame the clock and password prompt. Unlock and the stones pass by as your wallpaper grows to fill the screen. Your windows fade into view at their normal size.

![Three Stones opening onto a moonlit mountain lake and a simulated desktop](preview.gif)

[Still preview](preview.png) · [Four themes](docs/themes.png) · [Original ASCII drawing](docs/three-stones.txt) · [MIT license](LICENSE)

The drawing stays still while you type. The 1.1-second animation starts after a successful unlock. It uses your active wallpaper or a poster frame for video backgrounds. If neither is ready, the doorway opens directly onto the desktop. Three Stones takes no screenshots of your windows. The demo uses an original landscape, a mock terminal and dummy input.

## Before installing

Three Stones is a replacement for the **Omarchy session lock**. It leaves the boot prompt, login greeter and PAM configuration alone. It runs inside the shell, handles password input and uses Omarchy’s password and fingerprint services. Review the code before enabling it. Use one lock replacement at a time and change plugins only while unlocked.

Tested on **Omarchy 4.6.3** with its packaged Quickshell, Hyprland, lock service and JetBrainsMono Nerd Font. Use the standard Omarchy desktop packages. Fingerprints require an existing Omarchy enrollment. Video posters use Omarchy’s own helper and `ffmpegthumbnailer`. The shader is precompiled. No build step, network service or Aether installation is required.

## Install

Add the plugin with the Omarchy CLI. If prompted to enable it immediately, choose **No** so you can check compatibility first.

```bash
omarchy plugin add https://github.com/betnbd/omarchy-three-stones.git
cd ~/.config/omarchy/plugins/io.github.betnbd.three-stones
bash tests/check.sh
```

If the checks pass, enable Three Stones and inspect the service state.

```bash
omarchy plugin enable io.github.betnbd.three-stones
omarchy-shell lock status
```

Confirm that `passwordPam` is `true` and `realScreens` is positive before locking. If either check fails, restore the built-in lock with `omarchy plugin enable omarchy.lock` while the desktop is still unlocked.

For a visual preview, run `omarchy-shell lock preview`. Click to dismiss it, or run `omarchy-shell lock hidePreview` from another terminal. The preview ignores typing. Use the normal lock shortcut to try the full transition.

## Themes and motion

The stones take their highlights from the foreground and their shading from the accent. Three Stones follows Omarchy’s current palette, including custom themes. In Aether, use **Apply theme** to activate a palette. The password prompt, clock and status text adjust for contrast.

![Three Stones in Solitude, Retro 82, Catppuccin Latte and Hackerman](docs/themes.png)

The passage is on by default, including when desktop animations are disabled. Set the preference while unlocked. Changes apply on the next lock.

| Preference | Command |
| --- | --- |
| Follow Omarchy’s animation setting | `echo system > ~/.config/omarchy/three-stones-motion` |
| Skip the passage | `echo off > ~/.config/omarchy/three-stones-motion` |
| Always play the passage | `echo on > ~/.config/omarchy/three-stones-motion` |

The visual layer accepts no input. Your desktop is already unlocked during the transition, so keystrokes and clicks go to your applications. Software rendering uses a simpler tinted zoom.

## Updates and removal

This plugin includes a copy of the Omarchy lock service. It does **not** inherit later authentication fixes automatically. After upgrading Omarchy, rerun `bash ~/.config/omarchy/plugins/io.github.betnbd.three-stones/tests/check.sh`. If it reports a mismatch, switch back to the stock lock until compatibility is confirmed. Review changes before updating the plugin.

To switch back and remove Three Stones, run these commands while unlocked.

```bash
omarchy plugin enable omarchy.lock
omarchy-shell lock status
omarchy plugin remove io.github.betnbd.three-stones
```

The optional motion preference stays in your configuration. You can delete that single file if you no longer need it.

## Source and verification

- [Service.qml](scene/Service.qml) and [FingerprintModel.js](scene/FingerprintModel.js) retain Omarchy 4.6.3’s password and fingerprint handling. The only service changes are in the [wallpaper patch](tests/wallpaper.diff). It preloads the wallpaper directly because third-party plugins cannot share the shell’s background service. [LockView.qml](scene/LockView.qml) adapts its layout and preserves the original input handling.
- [StonePalette.qml](scene/StonePalette.qml) maps the theme onto the 4K glyph mask. [StoneGate.qml](scene/StoneGate.qml) shares it between the opaque lock and the desktop overlay.
- [ThreeStones.qml](scene/ThreeStones.qml) listens for the service’s unlock event. [Arrival.qml](scene/Arrival.qml) scales the wallpaper. [passage.frag](scene/passage.frag) projects the stone faces and opens the center.

To rebuild the shader after editing it, use Qt 6 Shader Tools from the repository root.

```bash
/usr/lib/qt6/bin/qsb --qt6 -o scene/passage.frag.qsb scene/passage.frag
```

The [local checks](tests/check.sh) verify the full difference between the bundled and installed services against the reviewed wallpaper patch and validate the manifest and assets without locking the session. They do not exercise PAM or prove the plugin is secure.

## License

[MIT](LICENSE). Three Stones is a community plugin based on [Omarchy’s lock plugin](https://github.com/omacom/omarchy/tree/v4.6.3/shell/plugins/lock). The original Omarchy code retains David Heinemeier Hansson’s copyright.
