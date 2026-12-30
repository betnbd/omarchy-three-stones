#!/usr/bin/python3 -I
"""Install or remove the optional Three Stones visuals on Omarchy 4.6.3."""

import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import pwd
import stat
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SCENE = HERE.parent / "scene"
STOCK = Path("/usr/share/omarchy")
SPLASH = STOCK / "default/splash/ui/Splash.qml"
COVER = STOCK / "shell/startup-cover.qml"
BASE = Path("usr/local/share/omarchy-three-stones")
MANIFEST = BASE / "installed.sha256"
COMMONS = BASE / "desktop/Commons"
LINK = STOCK / "shell/Commons"
HOOK = Path("etc/initcpio/install/omarchy-three-stones")
GREET = Path("etc/systemd/system/greetd.service.d/50-omarchy-three-stones.conf")
ENV = Path("etc/xdg/uwsm/env-hyprland.d/95-three-stones")
CONFIG = Path("etc/mkinitcpio.conf.d/zz-omarchy-three-stones.conf")
# Publish the hook configuration last, remove it first.
BINDINGS = (HOOK, GREET, ENV, CONFIG)
INSTALLER = BASE / "install.py"
EXECUTABLES = {BASE / "prepare-greeter", BASE / "bin/quickshell"}
# The receipt authorizes removal only for this exact set of files. Include
# neither the receipt itself nor the Commons link in its list of digests.
TRACKED = set(BINDINGS) | EXECUTABLES | {INSTALLER} | {BASE / name for name in (
    "boot.sha256", "desktop.sha256", "greeter.sha256", "stock.sha256",
    "boot/Splash.qml", "greeter/Splash.qml", "frame/StoneFrame.qml", "frame/stones.png",
    "desktop/StoneFrame.qml", "desktop/stones.png", "desktop/StartupPassage.qml",
    "desktop/startup-cover.qml", "desktop/Arrival.qml", "desktop/StoneGate.qml",
    "desktop/StonePalette.qml", "desktop/passage.frag.qsb",
)}
ROOT = Path("/")
SYSTEM_ENV = {"PATH": "/usr/bin:/bin", "HOME": "/root", "LC_ALL": "C"}
STUB_IMAGE = Path("/sys/firmware/efi/efivars/StubImageIdentifier-4a67b082-0a4c-41cf-b6c7-440b29bb8c4f")


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def checked(path):
    require(path.is_file() and not path.is_symlink(), f"Expected a regular file at {path}")
    return path.read_bytes()


def write(path, data, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    out = path.open("xb")
    try:
        with out:
            out.write(data)
        path.chmod(mode)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def patch(source, diff):
    return subprocess.run(
        ["/usr/bin/patch", "--batch", "--forward", "--fuzz=0", "--reject-file=-",
         "--silent", "--output=-", str(source)],
        input=checked(HERE / diff), stdout=subprocess.PIPE, env=SYSTEM_ENV, check=True
    ).stdout


def hashes(root, paths, absolute=False):
    lead = "/" if absolute else ""
    return "".join(f"{digest(root / p)}  {lead}{p}\n" for p in sorted(paths)).encode()


def check_stock(source):
    subprocess.run(["/usr/bin/sha256sum", "--check", "--quiet", str(source)],
                   check=True, env=SYSTEM_ENV)


def warn_custom_image(backends=None, variable=STUB_IMAGE):
    # systemd-stub reports the running unified kernel image. The boot loader's
    # own path can differ. Never open or print the firmware-supplied path.
    try:
        with variable.open("rb") as stream:
            raw = stream.read(4097)
        if len(raw) > 4096:
            return
        # efivarfs prefixes the UTF-16LE string with four attribute bytes.
        name = raw[4:].decode("utf-16-le").rstrip("\0").replace("\\", "/").casefold()
        image = Path(name.lstrip("/"))
        if not name.isprintable() or image.suffix != ".efi" or image.parent == Path("efi/linux"):
            return
        if backends is None:
            backends = subprocess.check_output(
                ["/usr/bin/omarchy-boot-backend", "--managed"], env=SYSTEM_ENV,
                text=True, stderr=subprocess.DEVNULL).split()
    except (OSError, UnicodeError, subprocess.CalledProcessError):
        return
    if "limine" in backends:
        print("[Warning] This boot used a kernel image outside EFI/Linux. "
              "Limine may leave it unchanged. The disk prompt can keep its original "
              "appearance even when the desktop animation works.", file=sys.stderr)


def stage(root, uid):
    require(uid > 0, "Choose an unprivileged desktop account with --uid")
    check_stock(HERE / "stock.sha256")
    require(not root.exists() and not root.is_symlink(), "Choose a new staging directory")
    root.mkdir(mode=0o755)
    base = root / BASE
    splash = patch(SPLASH, "splash.patch")
    prompt = b'Qt.resolvedUrl("StoneFrame.qml")'
    require(splash.count(prompt) == 1, "Unexpected boot artwork reference")
    # Both stages use the same masked field. The greeter sees only a file
    # mount for Splash.qml. Its decorative Loader uses a system asset path.
    write(base / "boot/Splash.qml", splash)
    write(base / "greeter/Splash.qml", splash.replace(
        prompt, b'"file:///usr/local/share/omarchy-three-stones/frame/StoneFrame.qml"'))
    write(base / "desktop/startup-cover.qml", patch(COVER, "startup-cover.patch"))
    for target in ("frame", "desktop"):
        write(base / target / "StoneFrame.qml", checked(HERE / "StoneFrame.qml"))
        write(base / target / "stones.png", checked(SCENE / "stones.png"))
    write(base / "desktop/StartupPassage.qml", checked(HERE / "StartupPassage.qml"))
    for name in ("Arrival.qml", "StoneGate.qml", "StonePalette.qml", "passage.frag.qsb"):
        write(base / "desktop" / name, checked(SCENE / name))
    for target in ("boot", "greeter", "desktop"):
        members = list((base / target).iterdir())
        if target != "desktop":
            members.extend((base / "frame").iterdir())
        paths = [p.relative_to(root) for p in members]
        write(base / (target + ".sha256"), hashes(root, paths, absolute=True))
    write(base / "stock.sha256", checked(HERE / "stock.sha256"))
    write(base / "install.py", checked(HERE / "install.py"))
    write(base / "prepare-greeter", checked(HERE / "prepare-greeter"), 0o755)
    write(base / "bin/quickshell", checked(HERE / "quickshell"), 0o755)
    write(root / GREET, checked(HERE / "greetd.conf"))
    write(root / HOOK, checked(HERE / "initcpio"))
    write(root / CONFIG, checked(HERE / "hooks.conf"))
    write(root / ENV, checked(HERE / "uwsm-env").replace(b"@UID@", str(uid).encode()))
    files = [p.relative_to(root) for p in root.rglob("*") if p.is_file()]
    write(root / MANIFEST, hashes(root, files))
    (root / COMMONS).symlink_to(LINK)


def trusted_parents(path, root):
    # Never publish through a writable or redirected parent directory.
    for parent in path.parents:
        if parent == root:
            break
        if parent.is_symlink():
            raise RuntimeError(f"Refusing symlink directory {parent}")
        if parent.exists():
            st = parent.stat()
            require(parent.is_dir() and not st.st_mode & 0o022 and st.st_uid == root.stat().st_uid,
                    f"Unsafe directory {parent}")


def trusted_source(path, root=ROOT):
    """Only process a protected copy of the installer and its inputs."""
    trusted_parents(path, root)
    info = path.lstat()
    require((stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode))
            and info.st_uid == root.stat().st_uid and not info.st_mode & 0o022,
            "Use the verified administrator-owned bundle described in docs/boot.md")


def check_sources(install):
    trusted_source(HERE / "install.py")
    if install:
        for directory in (HERE, SCENE):
            trusted_source(directory)
            for item in directory.iterdir():
                trusted_source(item)
                require(item.is_file(), "Unexpected directory in installation bundle")


def verify(root, name, expected, *, partial):
    path = root / name
    trusted_parents(path, root)
    try:
        info = path.lstat()
    except FileNotFoundError:
        if partial and name != MANIFEST:
            return False
        raise RuntimeError(f"Missing {path}. Inspect it before continuing.") from None

    if name == COMMONS:
        valid = stat.S_ISLNK(info.st_mode) and path.readlink() == LINK
    else:
        mode = 0o755 if name in EXECUTABLES else 0o644
        valid = (stat.S_ISREG(info.st_mode) and stat.S_IMODE(info.st_mode) == mode
                 and digest(path) == expected)
    require(valid and info.st_uid == root.stat().st_uid,
            f"Changed {path}. Inspect it before continuing.")
    return True


def inventory(root, *, partial=False):
    manifest = root / MANIFEST
    trusted_parents(manifest, root)
    receipt = checked(manifest)
    files = {}
    for line in receipt.decode().splitlines():
        expected, _, name = line.partition("  ")
        path = Path(name)
        require(path in TRACKED and str(path) == name and path not in files,
                f"Unexpected or duplicate manifest entry {path}")
        require(len(expected) == 64 and all(c in "0123456789abcdef" for c in expected),
                "Invalid manifest digest")
        files[path] = expected
    require(files.keys() == TRACKED, "Incomplete installation manifest")
    files[COMMONS] = None
    files[MANIFEST] = hashlib.sha256(receipt).hexdigest()
    for name, expected in files.items():
        verify(root, name, expected, partial=partial)
    return files


def rebuild():
    subprocess.run(["/usr/bin/omarchy-boot-rebuild"], env=SYSTEM_ENV, check=True)
    subprocess.run(["/usr/bin/systemctl", "daemon-reload"], env=SYSTEM_ENV, check=True)


def remove(root, apply):
    # Missing files are normal when resuming. A missing receipt, a dangling
    # link or a modified file must still stop removal before the first unlink.
    files = inventory(root, partial=True)

    def discard(name):
        if verify(root, name, files[name], partial=True):
            (root / name).unlink()

    def prune(folder):
        # Nonempty directories may contain files added by the administrator.
        try:
            (root / BASE / folder).rmdir()
        except OSError:
            pass

    try:
        # Rebuilding is idempotent. Keep the removal tool and complete receipt
        # through any failed rebuild, including rollback of a failed install.
        for name in reversed(BINDINGS):
            discard(name)
        apply()
        require(inventory(root, partial=True) == files, "Installation changed during rebuild")
        require(not any(os.path.lexists(root / p) for p in BINDINGS),
                "Integration files reappeared during rebuild")
        for name in files:
            if name not in (*BINDINGS, INSTALLER, MANIFEST):
                discard(name)
        for folder in ("bin", "boot", "desktop", "frame", "greeter"):
            prune(folder)
        discard(INSTALLER)
        discard(MANIFEST)
        prune("")
    except BaseException:
        print("Removal interrupted. Inspect changed files, then retry remove before rebooting. "
              "Use the verified recovery bundle in docs/boot.md if the installed tool is gone.",
              file=sys.stderr)
        raise


def publish_path(source, target):
    # Prepare a complete file or directory on the destination filesystem.
    # GNU mv refuses an occupied destination and never falls back to copying.
    subprocess.run(["/usr/bin/mv", "--no-copy", "--update=none-fail", "-T", "--",
                    str(source), str(target)], env=SYSTEM_ENV, check=True)


def publish(root, staged, apply):
    files = inventory(staged)
    for name in (BASE, *BINDINGS):
        target = root / name
        trusted_parents(target, root)
        # A stop just after deleting the final receipt can leave an empty base.
        if name == BASE and not target.is_symlink() and target.is_dir():
            trusted_parents(target / "install.py", root)
            require(not any(target.iterdir()), f"Refusing to replace existing {target}")
        else:
            require(not os.path.lexists(target), f"Refusing to replace existing {target}")

    # Publish the complete recovery tool and receipt together before exposing
    # any system integration. A crash from this point on can use remove.
    base = root / BASE
    base.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base.parent) as scratch:
        bundle = Path(scratch) / "bundle"
        for name in files:
            if name not in BINDINGS and name != COMMONS:
                write(bundle / name.relative_to(BASE), checked(staged / name),
                      0o755 if name in EXECUTABLES else 0o644)
        (bundle / COMMONS.relative_to(BASE)).symlink_to(LINK)
        if base.is_dir():
            base.rmdir()
        publish_path(bundle, base)

    try:
        for name in BINDINGS:
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=target.parent) as scratch:
                item = Path(scratch) / "binding"
                write(item, checked(staged / name))
                publish_path(item, target)
        require(inventory(root) == files, "Published files differ from staging")
        apply()
    except BaseException:
        print("Install failed. Rolling back. Do not reboot until the stock rebuild succeeds.",
              file=sys.stderr)
        remove(root, apply)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    preview = commands.add_parser("stage", help="prepare a new directory without activating anything")
    preview.add_argument("directory", type=Path)
    preview.add_argument("--uid", type=int, default=os.getuid())
    install = commands.add_parser("install")
    install.add_argument("--uid", type=int, required=True, help="desktop account's numeric UID")
    commands.add_parser("status")
    commands.add_parser("remove")
    args = parser.parse_args()
    os.umask(0o022)
    if args.action == "stage":
        require(os.geteuid() != 0, "Run stage as your ordinary account")
        stage(args.directory.absolute(), args.uid)
        print("Staged only. No boot, system or session settings changed.")
        return
    if args.action == "status":
        require((ROOT / MANIFEST).is_file(), "Three Stones boot extension is not installed.")
        inventory(ROOT)
        check_stock(ROOT / BASE / "stock.sha256")
        warn_custom_image()
        print("Installed files match. This check does not verify the boot image.")
        return
    require(os.geteuid() == 0, "Run install/remove with administrator privileges")
    require(sys.flags.isolated, "Invoke /usr/bin/python3 -I for privileged installation")
    os.chdir("/")
    check_sources(args.action == "install")
    with open("/run/omarchy-three-stones.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(not Path("/var/lib/pacman/db.lck").exists(), "Wait for package updates to finish")
        backends = subprocess.check_output(["/usr/bin/omarchy-boot-backend", "--managed"],
                                          env=SYSTEM_ENV, text=True).split()
        require(backends and set(backends) <= {"limine", "systemd-boot"},
                "Omarchy must manage the boot images")
        if args.action == "install":
            pwd.getpwuid(args.uid)
            warn_custom_image(backends)
            with tempfile.TemporaryDirectory(dir="/run") as tmp:
                staged = Path(tmp) / "image"
                stage(staged, args.uid)
                publish(ROOT, staged, rebuild)
        else:
            remove(ROOT, rebuild)
        print("Complete. Reboot when ready. The active session and greetd were not restarted.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, KeyError, subprocess.CalledProcessError, ValueError) as exc:
        sys.exit(f"Three Stones: {exc}")
