# Three Stones at boot and login

[Back to the session lock](../README.md) · [Disk unlock](boot.png) · [Account login](login.png) · [Removal](#removal) · [Recovery](#recovery)

The optional extension draws the doorway before the desktop exists. Its installer runs separately from the marketplace plugin. It changes system startup files and rebuilds boot images. **Read the recovery steps and review the files under [boot](../boot/) before giving it administrator access.**

| When | What appears |
| --- | --- |
| Encrypted boot | An ASCII doorway around Omarchy’s disk passphrase field. A small lock identifies the disk prompt. |
| Account sign-in | A clock, date and account password field, including after logout. |
| Desktop ready | The progress bar finishes and the wallpaper grows through the opening. |
| Lock and wake | The [session plugin](../README.md) handles this separately, if enabled. |

The system keeps its configured automatic sign-in behavior. An encrypted machine with automatic sign-in normally shows only the disk prompt on boot. Installing the extension adds no extra password step. A system configured to skip a prompt will continue to skip it.

## Requirements

- Packaged Omarchy **4.6.3**, the matching [stock files](../boot/stock.sha256), the Quickshell-based `omarchy-splash` mkinitcpio hook, and the normal greetd, UWSM and Hyprland startup path.
- An Omarchy-managed boot loader, systemd, mkinitcpio, Python 3, GNU patch and GNU coreutils with `mv --no-copy --update=none-fail`. The preflight requires an ordinary user account. Installation and removal require administrator privileges. The snapshot command below uses Snapper.
- A working boot recovery option, adequate free space on the boot partition, and the passphrase for any encrypted volume. Keep the computer powered while boot images are rebuilt.

The install is version-specific. A custom greeter, another boot splash, a custom Quickshell executable or a different startup command may bypass some or all of the visuals. A system using Plymouth instead of the Omarchy Quickshell hook will not get the disk-unlock artwork.

## Inspect and install

Use a reviewed, trusted checkout. Run the following from the repository root. No entry in the shell plugin manifest runs the installer.

```bash
sha256sum -c boot/stock.sha256
/usr/bin/python3 -I tests/test-boot.py
/usr/bin/python3 -I tests/test-recovery.py
```

These tests use temporary directories and simulated rebuilds. They check write failures, changed files, incomplete manifests and Omarchy updates. The [recovery test](../tests/test-recovery.py) stops a child process during installation, removal and rollback, then tries again. Neither test changes your running system or requests a password. You can also inspect the generated files in a new directory of your choice.

```bash
/usr/bin/python3 -I boot/install.py stage ./three-stones-stage
```

Stop if the checks fail. Check available space and create a recovery snapshot before proceeding. Confirm that a root snapshot exists.

```bash
df -h /boot
omarchy snapshot create
omarchy snapshot list
```

To install for the current desktop account, run the next commands one at a time. The disk prompt and login artwork apply to the whole machine.

```bash
sudo /usr/bin/python3 -I boot/install.py install --uid "$(id -u)"
/usr/bin/python3 -I /usr/local/share/omarchy-three-stones/install.py status
```

Wait for the boot rebuild to finish successfully. The status command checks installed files and stock compatibility. It cannot confirm that a physical boot or login succeeded. Save work and reboot when ready. Restarting greetd from a running desktop can end that session.

### Original disk prompt followed by the Three Stones animation

The disk prompt runs from the boot image. The animation starts later from the desktop. If firmware starts a custom unified kernel image, Omarchy can successfully rebuild its managed images while the custom image keeps the original prompt.

On systems managed by Limine, `install` and `status` warn when systemd-stub reports a running image outside `EFI/Linux`. The check reads `StubImageIdentifier` without displaying the image path or changing boot entries. If the variable is unavailable or the image is in the usual directory, there is no warning. Check which image the machine actually starts before assuming a rebuild will update the prompt. Keep any custom kernel and recovery entry intact.

For a pinned kernel, check with the image maintainer about a [systemd-stub companion file](https://man.archlinux.org/man/systemd-stub.7.en) for that specific image. A compatible add-on can supply the three visual files while preserving the kernel, its drivers and the native password controls. The standard installer does not create or remove custom EFI companions. Verify the embedded layout, kernel version and platform signing requirements before using one.

## How it works

- **Disk unlock.** A [build hook](../boot/initcpio) adds a [patched copy](../boot/splash.patch) of Omarchy’s layout, [StoneFrame.qml](../boot/StoneFrame.qml) and the [glyph mask](../scene/stones.png) to the boot image. The native password model, keyboard handlers, disk-unlock program and console fallback stay in place. The artwork uses software rendering. The extension copies no user wallpaper, credentials or desktop captures into the image.
- **Login.** A [greetd drop-in](../boot/greetd.conf) makes a read-only replacement layout visible inside the service’s mount namespace. The [preparation helper](../boot/prepare-greeter) checks compatibility first. The login controller, PAM files and greetd configuration stay in place. Both prompts use Omarchy’s existing splash palette, including theme changes that Omarchy exports to the system.
- **Desktop.** A [UWSM environment file](../boot/uwsm-env) gives the chosen account a [Quickshell wrapper](../boot/quickshell). Only Omarchy’s exact startup-cover invocation selects the [adapted cover](../boot/startup-cover.patch). Other invocations pass through to the packaged Quickshell. The desktop keeps its normal ready signal, first-setup image and ten-second fallback. The [transition](../boot/StartupPassage.qml) loads the current still wallpaper after sign-in. A missing, late or video background opens directly onto the live desktop. No extra authentication happens during this animation.
- **Motion.** The desktop honors the same `~/.config/omarchy/three-stones-motion` settings as the lock. Use `off` for a simple fade, `system` to respect reduced motion or `on` for the full passage. The default is `on`.

The [installer](../boot/install.py) puts root-owned assets, integrity records and the removal tool in `/usr/local/share/omarchy-three-stones/`. It also adds four files.

```text
/etc/initcpio/install/omarchy-three-stones
/etc/mkinitcpio.conf.d/zz-omarchy-three-stones.conf
/etc/systemd/system/greetd.service.d/50-omarchy-three-stones.conf
/etc/xdg/uwsm/env-hyprland.d/95-three-stones
```

The installer refuses conflicting files. It publishes the removal tool and file inventory together before connecting any system hooks. It calls [Omarchy’s boot rebuild tool](https://github.com/omacom/omarchy/blob/v4.6.3/bin/omarchy-boot-rebuild) and reloads systemd unit definitions. If activation fails, rollback uses the same recovery steps as removal. **Do not reboot after an unsuccessful recovery build.**

## Removal

From an unlocked session or a text console, run the installed copy. This works after deleting the repository or the shell plugin.

```bash
sudo /usr/bin/python3 -I /usr/local/share/omarchy-three-stones/install.py remove
```

Wait for a successful stock rebuild, then reboot. The session lock and its motion preference are independent. To update the extension, remove the installed copy first, review the new checkout, rerun the tests, and install it again. A plugin update alone never rewrites boot images.

After an Omarchy update, rerun `status`. If a pinned file changes, the next boot image build, login service start and desktop launch each check compatibility before applying their visuals. An already-built boot image retains its contents until rebuilt. Avoid changing the expected hashes to force compatibility.

### Interrupted removal or rollback

**Keep the computer running until the stock rebuild succeeds.** Check available space and correct the reported problem. Then rerun the same `remove` command. Starting with 1.3.1, removal checks every remaining file before disconnecting the hooks. It rebuilds the stock boot images and reloads systemd before deleting the artwork, installer and finally the inventory. A retry accepts files already removed. It stops on changed files, permissions, links or incomplete inventory records.

If only the inventory remains, or the installed tool predates 1.3.1, use the newer tool from a reviewed checkout of this repository. From the repository root run

```bash
sudo /usr/bin/python3 -I boot/install.py remove
```

Inspect any flagged modifications and preserve your edits before retrying. If an older interrupted removal lost `installed.sha256` while integration files remain, neither tool can verify ownership. Restore the matching inventory from a backup or use the pre-install snapshot. Never substitute an inventory from a different installation.

## Recovery

1. **Disk prompt missing or unreadable.** On this version, press Escape to use the text prompt. If necessary, edit the boot entry for one boot and append `plymouth.enable=0` to skip the graphical splash. Disk encryption remains in effect. See the [Omarchy splash hook](https://github.com/omacom/omarchy/blob/v4.6.3/etc/initcpio/hooks/omarchy-splash).
2. **Graphical login does not appear.** Switch to a text console with Ctrl+Alt+F3, sign in, and run the removal command above. Use the same command if the desktop cover fails to clear.
3. **Rebuild interrupted.** Follow the [retry instructions](#interrupted-removal-or-rollback). If an older removal already deleted all extension files, correct the underlying problem, run `sudo /usr/bin/omarchy-boot-rebuild` and then `sudo systemctl daemon-reload`. Confirm success before restarting.
4. **System will not boot.** Start the known-good pre-install snapshot or use your recovery media. Keep a copy of the [Omarchy snapshot instructions](https://github.com/omacom/omarchy/blob/v4.6.3/bin/omarchy-snapshot) available off the machine.

## Verification scope

The screenshots use isolated Quickshell windows and dummy input. The layouts were exercised on headless Wayland at standard, HiDPI and portrait sizes. Tests covered typed input, visibility, keyboard layout selection, dismissal, progress, the desktop reveal, reduced effects, missing wallpaper, first setup, and timeout. A staged mkinitcpio build verified the included graphics and unchanged stock controllers. These checks do not exercise a real passphrase, PAM authentication or a cold boot on your hardware.
