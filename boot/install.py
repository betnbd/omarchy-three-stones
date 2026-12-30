#!/usr/bin/python3 -I
"""Install or remove the optional Three Stones visuals on Omarchy 4.6.3."""

import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import pwd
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
    # Both stages retain the native controls. The greeter sees only a file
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


def inventory(root):
    manifest = root / MANIFEST
    trusted_parents(manifest, root)
    files = []
    for line in checked(manifest).decode().splitlines():
        expected, name = line.split("  ", 1)
        p = Path(name)
        require(".." not in p.parts and (p.is_relative_to(BASE) or p in BINDINGS),
                f"Unexpected manifest entry {p}")
        path = root / p
        trusted_parents(path, root)
        require(path.is_file() and not path.is_symlink() and digest(path) == expected,
                f"Missing or changed {path}. Inspect it before continuing.")
        files.append(p)
    require(set(BINDINGS).issubset(files), "Incomplete installation manifest")
    require((root / COMMONS).is_symlink() and (root / COMMONS).readlink() == LINK,
            "Unexpected Commons link")
    return [p for p in files if p not in BINDINGS] + [COMMONS, MANIFEST, *BINDINGS]


def discard(root, files):
    for name in reversed(files):
        (root / name).unlink()
    # Leave any independently added files in place.
    for name in ("bin", "boot", "desktop", "frame", "greeter", ""):
        try:
            (root / BASE / name).rmdir()
        except OSError:
            pass


def rebuild():
    subprocess.run(["/usr/bin/omarchy-boot-rebuild"], env=SYSTEM_ENV, check=True)
    subprocess.run(["/usr/bin/systemctl", "daemon-reload"], env=SYSTEM_ENV, check=True)


def remove(root, apply):
    files = inventory(root)
    try:
        discard(root, files)
        apply()
    except BaseException:
        print("Removal interrupted. Check the extension files and disk space. Before rebooting, "
              "run /usr/bin/omarchy-boot-rebuild and systemctl daemon-reload as root.",
              file=sys.stderr)
        raise


def publish(root, staged, apply):
    files = inventory(staged)
    for name in (BASE, *BINDINGS):
        target = root / name
        trusted_parents(target, root)
        require(not os.path.lexists(target), f"Refusing to replace existing {target}")
    installed = []
    rebuilding = False
    try:
        (root / BASE).mkdir(parents=True, mode=0o755)
        for name in files:
            target = root / name
            if name == COMMONS:
                target.symlink_to(LINK)
            else:
                source = staged / name
                write(target, checked(source), source.stat().st_mode & 0o777)
            installed.append(name)
        inventory(root)
        rebuilding = True
        apply()
    except BaseException:
        print("Install failed. Removing Three Stones additions.", file=sys.stderr)
        if rebuilding:
            print("Rebuilding stock images. Do not reboot until this succeeds.", file=sys.stderr)
            remove(root, apply)
        else:
            discard(root, installed)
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
