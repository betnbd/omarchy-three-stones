#!/usr/bin/python3 -I
"""Stage, exercise and remove the extension in disposable directories only."""

from contextlib import redirect_stderr
from io import StringIO
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch


def expect_failure(callback):
    try:
        callback()
    except (RuntimeError, OSError):
        return
    raise AssertionError("operation should have failed")


def test_boot_image_warning():
    # Synthetic efivarfs records only. No access to the real EFI partition.
    installer = Path(__file__).resolve().parents[1] / "boot/install.py"
    warn = runpy.run_path(str(installer))["warn_custom_image"]
    with TemporaryDirectory() as tmp:
        variable = Path(tmp) / "stub-image"

        def report(backends):
            output = StringIO()
            with redirect_stderr(output):
                warn(backends, variable)
            return output.getvalue()

        def record(name):
            variable.write_bytes(b"\x06\0\0\0" + (name + "\0").encode("utf-16-le"))

        assert not report(["limine"])
        for data in (b"", b"\0" * 5, b"\0" * 4097):
            variable.write_bytes(data)
            assert not report(["limine"])
        for name in (r"\EFI\Linux\main.efi", "efi/LINUX/MAIN.EFI", "invalid", "bad\0name.efi"):
            record(name)
            assert not report(["limine"])
        record(r"\EFI\alternate\sample.efi")
        assert not report(["systemd-boot"])
        message = report(["limine"])
        assert "disk prompt" in message and "sample" not in message and "alternate" not in message
        with patch("subprocess.check_output", return_value="limine\n"):
            assert report(None) == message
        with patch("subprocess.check_output", side_effect=OSError):
            assert not report(None)


def run():
    if os.geteuid() == 0:
        raise SystemExit("Run the staging test as your ordinary account")
    boot = Path(__file__).resolve().parents[1] / "boot"
    api = runpy.run_path(str(boot / "install.py"))
    test_boot_image_warning()
    uid = os.getuid()
    base = api["BASE"]
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        image = tmp / "stage"
        root = tmp / "test-root"
        root.mkdir()
        api["stage"](image, uid)
        files = api["inventory"](image)
        assert (image / api["COMMONS"]).resolve() == api["LINK"]
        # The native TextInput, password actions and keyboard handling are unchanged.
        marker = b"  TextInput {"
        stock = api["SPLASH"].read_bytes()
        assert marker in stock
        for target in ("greeter", "boot"):
            decorated = (image / base / target / "Splash.qml").read_bytes()
            assert decorated[decorated.index(marker):] == stock[stock.index(marker):]
        assert b"file:///usr/local" not in (image / base / "boot/Splash.qml").read_bytes()

        apply = lambda: None
        publish = lambda: api["publish"](root, image, apply)
        publish()
        # The installed copy must support removal without the checkout.
        bundled = runpy.run_path(str(root / base / "install.py"))
        assert files == bundled["inventory"](root)
        expect_failure(publish)
        assert files == api["inventory"](root)
        conflict = root / api["GREET"]
        value = conflict.read_bytes()
        conflict.write_bytes(b"foreign")
        expect_failure(lambda: api["remove"](root, apply))
        assert conflict.read_bytes() == b"foreign"
        conflict.write_bytes(value)

        # Only the complete, canonical set of managed paths may be removed.
        receipt = root / api["MANIFEST"]
        valid = receipt.read_bytes()
        first = valid.splitlines(keepends=True)[0]
        extra = root / base / "personal"
        extra.write_bytes(b"keep")
        for invalid in (valid[len(first):], valid + first, valid + api["hashes"](root, [base / "personal"]),
                        valid.replace(b"  etc/", b"  ./etc/", 1), valid.replace(first[:1], b"!", 1)):
            receipt.write_bytes(invalid)
            expect_failure(lambda: api["remove"](root, apply))
            assert extra.read_bytes() == b"keep"
            assert all(os.path.lexists(root / p) for p in files)
        receipt.write_bytes(valid)
        extra.unlink()

        launcher = root / base / "bin/quickshell"
        launcher.chmod(0o644)
        expect_failure(lambda: api["inventory"](root))
        expect_failure(lambda: api["remove"](root, apply))
        assert launcher.exists()
        launcher.chmod(0o755)
        conflict.unlink()
        conflict.symlink_to("missing")
        expect_failure(lambda: api["remove"](root, apply))
        assert conflict.is_symlink()
        conflict.unlink()
        expect_failure(lambda: api["inventory"](root))
        conflict.write_bytes(value)
        bundled["remove"](root, apply)
        assert not any(os.path.lexists(root / p) for p in files)

        # Reject an unowned conflicting entry and a redirected parent.
        conflict.write_bytes(value)
        expect_failure(publish)
        conflict.unlink()
        (root / "usr/local/share").rmdir()
        (root / "usr/local/share").symlink_to(tmp)
        expect_failure(publish)
        (root / "usr/local/share").unlink()

        # A failed write must not leave even a partial configuration behind.
        print("Testing simulated write and rebuild failures and OS drift.", flush=True)
        with patch.object(Path, "chmod", side_effect=OSError("simulated write failure")):
            expect_failure(publish)
        assert not (root / base).exists()
        attempts = []

        def fail_first():
            attempts.append((root / api["CONFIG"]).exists())
            if len(attempts) == 1:
                raise RuntimeError("simulated rebuild failure")

        expect_failure(lambda: api["publish"](root, image, fail_first))
        assert attempts == [True, False]
        assert not any(os.path.lexists(root / p) for p in files)

        # An edit during the stock rebuild must survive the second validation.
        publish()
        edited = root / base / "boot/Splash.qml"
        before = edited.read_bytes()
        expect_failure(lambda: api["remove"](root, lambda: edited.write_bytes(b"keep")))
        assert edited.read_bytes() == b"keep" and receipt.exists()
        edited.write_bytes(before)
        api["remove"](root, apply)
        assert not any(os.path.lexists(root / p) for p in files)

        # Exercise the real mkinitcpio build hook and service helper against
        # the staged tree. Only constant absolute paths are redirected.
        def adapt(path):
            return path.read_text().replace("/" + str(base), str(image / base))

        for component in ("boot", "greeter", "desktop"):
            p = image / base / (component + ".sha256")
            p.write_text(adapt(p))
        build = tmp / "initrd"
        ui = build / "usr/lib/omarchy-splash/ui"
        ui.mkdir(parents=True)
        (ui / "Splash.qml").write_bytes(stock)
        hook = adapt(image / api["HOOK"])
        shell = """
set -eu
warning() { printf '%s\\n' "$*" >&2; }
add_file() { install -m "$3" "$1" "$BUILDROOT$2"; }
""" + hook + "\nbuild\n"
        env = {"BUILDROOT": str(build), "PATH": "/usr/bin"}
        subprocess.run(["/usr/bin/bash", "-c", shell], env=env, check=True)
        assert (ui / "Splash.qml").read_bytes() == (image / base / "boot/Splash.qml").read_bytes()
        assert (ui / "stones.png").is_file() and (ui / "StoneFrame.qml").is_file()
        gdir = tmp / "runtime"
        gdir.mkdir()
        greeter = adapt(image / base / "prepare-greeter").replace("/run/omarchy-three-stones", str(gdir))
        subprocess.run(["/usr/bin/sh", "-c", greeter], check=True)
        assert (gdir / "Splash.qml").read_bytes() == (image / base / "greeter/Splash.qml").read_bytes()

        wrapper = adapt(image / base / "bin/quickshell").replace(
            "exec /usr/bin/quickshell", "exec /usr/bin/printf '%s\\n'"
        )
        args = ["-n", "-p", str(api["COVER"])]
        env["OMARCHY_PATH"] = str(api["STOCK"])

        def launch(argv):
            return subprocess.check_output(
                ["/usr/bin/sh", "-c", wrapper, "quickshell", *argv], env=env, text=True
            ).strip()

        assert launch(args).endswith(str(image / base / "desktop/startup-cover.qml"))
        assert launch(["--help"]) == "--help"
        assert launch(["-p", str(api["COVER"])]).endswith(str(api["COVER"]))
        # Simulate OS drift. No visuals should override the stock handling.
        (gdir / "Splash.qml").unlink()
        (ui / "Splash.qml").write_bytes(stock)
        (image / base / "stock.sha256").write_text("0" * 64 + "  /dev/null\n")
        subprocess.run(["/usr/bin/bash", "-c", shell], env=env, check=True)
        subprocess.run(["/usr/bin/sh", "-c", greeter], check=True)
        assert (ui / "Splash.qml").read_bytes() == stock
        assert not (gdir / "Splash.qml").exists()
        assert launch(args).endswith(str(api["COVER"]))
        print("Three Stones staging, rollback, stock input and drift tests passed.")


if __name__ == "__main__":
    run()
