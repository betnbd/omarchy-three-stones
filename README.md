# Three Stones

A theme-aware ASCII lock screen for [Omarchy](https://omarchy.org). Two stone pillars and a lintel frame the clock and password prompt. Unlock and the stones pass by as your wallpaper grows to fill the screen. An optional [boot and login extension](docs/boot.md) brings the same doorway to startup and sign-in.

![Three Stones opening onto a moonlit mountain lake and a simulated desktop](preview.gif)

[Still preview](preview.png) · [Four themes](docs/themes.png) · [Original ASCII drawing](docs/three-stones.txt) · [MIT license](LICENSE)

The drawing stays still while you type. The 1.1-second animation starts after a successful unlock. It uses your active wallpaper or a poster frame for video backgrounds. If neither is ready, the doorway opens directly onto the desktop. Three Stones takes no screenshots of your windows. The demo uses an original landscape, a mock terminal and dummy input.

## Before installing

The **session lock** runs inside the shell, handles password input and uses Omarchy’s password and fingerprint services. Review the code before enabling it. Use one lock replacement at a time and change plugins only while unlocked.

The plugin installation below leaves boot and login alone. The **optional system extension** requires separate administrator approval, installs a boot image hook and a login service configuration, and rebuilds boot images. Both components keep the existing PAM configuration.

Tested on **Omarchy 4.6.3** with its packaged Quickshell, Hyprland, lock service and JetBrainsMono Nerd Font. Use the standard Omarchy desktop packages. Fingerprints require an existing Omarchy enrollment. Video posters use Omarchy’s own helper and `ffmpegthumbnailer`. The shader is precompiled. No build step, network service or Aether installation is required.

## Install

Add the plugin with the Omarchy CLI. If prompted to enable it immediately, choose **No** so you can check compatibility first.

```bash
omarchy plugin add https://github.com/betnbd/omarchy-three-stones.git
cd ~/.config/omarchy/plugins/io.github.betnbd.three-stones
bash tests/check.sh
```

The preflight checks both shader hashes and rebuilds the shader when the pinned compiler is available. If it reports a skipped rebuild, see [Verify the shader](#verify-the-shader) for the independent check.

If the checks pass, enable Three Stones and inspect the service state.

```bash
omarchy plugin enable io.github.betnbd.three-stones
omarchy-shell lock status
```

Confirm that `passwordPam` is `true` and `realScreens` is positive before locking. If either check fails, restore the built-in lock with `omarchy plugin enable omarchy.lock` while the desktop is still unlocked.

For a visual preview, run `omarchy-shell lock preview`. Click to dismiss it, or run `omarchy-shell lock hidePreview` from another terminal. The preview replaces the password field with **PREVIEW · SESSION UNLOCKED**, ignores typing and closes when locking starts. Never enter a password in a preview. Use the normal lock shortcut to try the full transition.

## Optional boot and login

| Encrypted disk at startup | Account login after logout |
| --- | --- |
| ![Two ASCII pillars around the disk passphrase field](docs/boot.png) | ![The same doorway with the clock and account password field](docs/login.png) |

Omarchy keeps its own disk unlock and account login prompts. The startup cover holds the doorway in place until the desktop is ready, then opens onto your wallpaper. Automatic sign-in stays as configured. The wallpaper stays on the desktop side of the handoff.

Read the [installation, compatibility and recovery guide](docs/boot.md) before installing. Upgrading or removing the session lock leaves this extension in place. To remove the system extension, follow the [separate removal steps](docs/boot.md#removal).

Version 1.3.2 keeps disk and account passwords masked across displays. The extension retains [resumable removal and rollback](docs/boot.md#interrupted-removal-or-rollback). Updating the session plugin leaves previously installed boot and login code in place. Follow the [system extension instructions](docs/boot.md#inspect-and-install) to upgrade it.

If you see the [original password prompt followed by the Three Stones animation](docs/boot.md#original-disk-prompt-followed-by-the-three-stones-animation), check which kernel image your firmware starts. A custom boot image can sit outside Omarchy’s rebuild process.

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

## Session lock updates and removal

This plugin includes a copy of the Omarchy lock service. It does **not** inherit later authentication fixes automatically. After upgrading Omarchy, rerun `bash ~/.config/omarchy/plugins/io.github.betnbd.three-stones/tests/check.sh`. If it reports a mismatch, switch back to the stock lock until compatibility is confirmed. Review changes before updating the plugin.

To switch back and remove Three Stones, run these commands while unlocked.

```bash
omarchy plugin enable omarchy.lock
omarchy-shell lock status
omarchy plugin remove io.github.betnbd.three-stones
```

The optional motion preference stays in your configuration. You can delete that single file if you no longer need it.

## Source and verification

- [Service.qml](scene/Service.qml) and [FingerprintModel.js](scene/FingerprintModel.js) retain Omarchy 4.6.3’s password and fingerprint handling. The only service changes are in the [wallpaper patch](tests/wallpaper.diff). The lock preloads the wallpaper only when a lock is requested and motion is enabled. It releases the hidden images on unlock. [LockView.qml](scene/LockView.qml) adapts its layout and preserves the original input handling.
- [StonePalette.qml](scene/StonePalette.qml) maps the theme onto the 4K glyph mask. [StoneGate.qml](scene/StoneGate.qml) shares it between the opaque lock and the desktop overlay.
- [ThreeStones.qml](scene/ThreeStones.qml) listens for the service’s unlock event. [Arrival.qml](scene/Arrival.qml) scales the wallpaper. [passage.frag](scene/passage.frag) projects the stone faces and opens the center.

The [local checks](tests/check.sh) verify the full difference between the bundled and installed services against the reviewed wallpaper patch and compare every scene file to a [reviewed digest list](tests/scene.sha256). They check preview behavior and validate the manifest without locking the session. A local digest list can change along with the code. Get the release from a trusted source. They do not exercise PAM or prove the plugin is secure.

## Verify the shader

[StoneGate.qml](scene/StoneGate.qml) loads [passage.frag.qsb](scene/passage.frag.qsb) for both the stationary stones and the unlock animation. To verify that the bundled file comes from the [GLSL source](scene/passage.frag), run this from the repository root. It works offline without starting Quickshell or loading the plugin.

```bash
bash tests/verify-shader.sh
```

The [verifier](tests/verify-shader.sh) checks both [SHA-256 digests](tests/shader.sha256), requires **qsb 6.12.1**, compiles to a temporary file and compares every byte with the bundled file. It exits with an error if the compiler is missing, the version differs, either checksum fails or the rebuilt bytes differ. It leaves the checkout untouched.

The reference build used Arch Linux x86-64 with `qt6-shadertools 6.12.1-1`, `qt6-base 6.12.1-1` and `zlib 1:1.4-1`. The reference `/usr/lib/qt6/bin/qsb` executable has SHA-256 `868d7e278f7dcba3c76df1561cbaeb321b713a20f25dea8df9de6c7477c66090`.

To reproduce the comparison directly with the reference toolchain, run these commands in Bash.

```bash
(
  set -eu
  qsb=/usr/lib/qt6/bin/qsb
  test "$("$qsb" --version)" = 'qsb 6.12.1'
  sha256sum --check --strict tests/shader.sha256
  rebuilt=$(mktemp --suffix=.qsb)
  trap 'rm -f -- "$rebuilt"' EXIT
  "$qsb" --qt6 -o "$rebuilt" scene/passage.frag
  cmp "$rebuilt" scene/passage.frag.qsb
  sha256sum "$rebuilt"
)
```

The rebuilt file should have SHA-256 `331031d6fc8511a4f81c0e63a73c2b47353c3ea1fc799642456a3911cbb30d53`. The compiler is only needed for reproduction or development.

## License

[MIT](LICENSE). Three Stones is a community plugin based on [Omarchy’s lock plugin](https://github.com/omacom/omarchy/tree/v4.6.3/shell/plugins/lock). The original Omarchy code retains David Heinemeier Hansson’s copyright.
