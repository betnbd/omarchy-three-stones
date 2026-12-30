#!/usr/bin/python3 -I
"""Stage, exercise and remove the extension in disposable directories only."""

from contextlib import redirect_stderr
from hashlib import sha256
from io import StringIO
import os
from pathlib import Path
import runpy
from shutil import copyfile
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch


# Reviewed outputs, independent of any checksums the installer generates.
LAYOUTS = {
    "boot": "08a08f159dcacca95570de123622c7e48db35e38674cf004e67d0cf83d4c4f1b",
    "greeter": "4b67ca6ba06185ab627b3e22d46ae42be7414a1d8e56f90c76f45659747aaefb",
}
FRAME = {
    "StoneFrame.qml": "b1e31779026340e8b96bff0bae7b012d673d609fc896a66bc03a7ce49f00dd59",
    "stones.png": "a6404ecd361f0dfe782be6ab42b103641fc20eb1141ed1c45e27c5c3af109694",
}


def test_layouts(bundle, stock):
    # Keep the stock hidden input and compose handler. The only changes in
    # key handling remove the reveal shortcuts and their timeout updates.
    input_start = '  TextInput {'
    input_end = '      text = ""\n    }'
    pressed = '    Keys.onPressed:'
    native_input = stock[stock.index(input_start):stock.index(input_end) + len(input_end)]
    native_keys = stock[stock.index(pressed):].replace(
        '      if (action === "toggleReveal") {\n'
        '        window.reveal(!window.password.revealed)\n'
        '      } else if (action === "nextLayout") {',
        '      if (action === "nextLayout") {'
    ).replace(
        '        window.password.touchReveal()\n'
        '      } else if (action === "reveal") {\n'
        '        window.reveal(true, true)\n', ''
    )
    for target, expected in LAYOUTS.items():
        data = (bundle / target / "Splash.qml").read_bytes()
        layout = data.decode()
        assert layout.count(input_start) == 1 and layout.count(native_input) == 1
        assert layout[layout.index(pressed):] == native_keys
        assert "reveal" not in layout.lower() and "Eye {" not in layout
        assert "text: window.password.text" not in layout
        assert sha256(data).hexdigest() == expected, f"Review changed {target}/Splash.qml"
    # The same controls run in both contexts exercised by the Qt fixture.
    assert (bundle / "boot/Splash.qml").read_bytes().replace(
        b'Qt.resolvedUrl("StoneFrame.qml")',
        b'"file:///usr/local/share/omarchy-three-stones/frame/StoneFrame.qml"'
    ) == (bundle / "greeter/Splash.qml").read_bytes()
    for target in ("frame", "desktop"):
        for name, expected in FRAME.items():
            assert sha256((bundle / target / name).read_bytes()).hexdigest() == expected, name


def test_masks_offscreen(tmp, bundle, stock):
    # Optional QtTest coverage. Keep the real controls and stock models but
    # replace the exclusive Wayland surface with an ordinary offscreen item.
    runner = Path("/usr/lib/qt6/bin/qmltestrunner")
    if not runner.is_file() or not Path("/usr/lib/qt6/qml/QtTest/qmldir").is_file():
        print("Skipping optional offscreen prompt tests (QtTest unavailable).")
        return
    test = tmp / "qt"
    test.mkdir(mode=0o700)
    layout = (bundle / "boot/Splash.qml").read_text()
    layout = layout.replace("import Quickshell\nimport Quickshell.Wayland\n", "")
    layout = layout.replace("PanelWindow {", "Rectangle {")
    layout = (layout[:layout.index("  anchors {")] + "  anchors.fill: parent\n" +
              layout[layout.index("  color: colors.background"):])
    layout = layout.replace("  id: window\n", """  id: window
  property alias dotCount: dots.count
  property alias inputItem: inputTarget
  property alias fieldItem: field
  property alias layoutButton: layoutIndicator
""")
    layout = layout.replace("    Repeater {\n      // Count", "    Repeater {\n      id: dots\n      // Count")
    layout = layout.replace("  TextInput {\n", "  TextInput {\n    id: inputTarget\n")
    (test / "TestSplash.qml").write_text(layout)
    for name in ("Password.qml", "Layouts.qml", "Lock.qml", "Keyboard.qml"):
        copyfile(stock.parent / name, test / name)
    for name in FRAME:
        copyfile(bundle / "frame" / name, test / name)
    copyfile(Path(__file__).with_name("tst_masked.qml"), test / "tst_masked.qml")
    env = {"PATH": "/usr/bin", "HOME": str(tmp), "XDG_RUNTIME_DIR": str(tmp),
           "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"}
    subprocess.run([runner, "-input", test], env=env, check=True, timeout=30)


def expect_failure(callback):
    try:
        callback()
    except (RuntimeError, OSError):
        return
    raise AssertionError("operation should have failed")


def test_sources(api, tmp):
    # Treat the test directory's owner as the administrator. Exercise the
    # actual validation logic without changing ownership or invoking sudo.
    here, scene = tmp / "boot", tmp / "scene"
    here.mkdir(mode=0o700)
    scene.mkdir(mode=0o700)
    installer, asset = here / "install.py", scene / "stones.png"
    installer.touch(mode=0o600)
    asset.touch(mode=0o600)
    trusted = api["trusted_source"]
    check = api["check_sources"]
    with patch.dict(check.__globals__, HERE=here, SCENE=scene,
                    trusted_source=lambda path: trusted(path, tmp)):
        check(True)
        installer.chmod(0o664)
        expect_failure(lambda: check(False))
        installer.chmod(0o600)
        asset.chmod(0o602)
        expect_failure(lambda: check(True))
        check(False)  # Recovery requires only a protected installer.
        asset.chmod(0o600)
        scene.chmod(0o770)
        expect_failure(lambda: trusted(asset, tmp))
        scene.chmod(0o700)
        original = Path.lstat
        foreign = SimpleNamespace(st_mode=asset.stat().st_mode, st_uid=0)
        with patch.object(Path, "lstat", lambda p: foreign if p == asset else original(p)):
            expect_failure(lambda: check(True))
        (scene / "link").symlink_to(asset)
        expect_failure(lambda: check(True))
        (scene / "link").unlink()
        redirected = tmp / "redirected"
        redirected.symlink_to(scene)
        expect_failure(lambda: trusted(redirected / asset.name, tmp))
        (scene / "unexpected").mkdir()
        expect_failure(lambda: check(True))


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
    if os.geteuid() == 0 or not __debug__:
        raise SystemExit("Run as an ordinary user with Python assertions enabled")
    boot = Path(__file__).resolve().parents[1] / "boot"
    api = runpy.run_path(str(boot / "install.py"))
    test_boot_image_warning()
    uid = os.getuid()
    base = api["BASE"]
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        test_sources(api, tmp)
        image = tmp / "stage"
        root = tmp / "test-root"
        root.mkdir()
        api["stage"](image, uid)
        files = api["inventory"](image)
        assert (image / api["COMMONS"]).resolve() == api["LINK"]
        stock = api["SPLASH"].read_bytes()
        test_layouts(image / base, stock.decode())
        test_masks_offscreen(tmp, image / base, api["SPLASH"])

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
        build_command = ["/usr/bin/bash", "-c", shell]
        subprocess.run(build_command, env=env, check=True)
        assert (ui / "Splash.qml").read_bytes() == (image / base / "boot/Splash.qml").read_bytes()
        for name, expected in FRAME.items():
            assert sha256((ui / name).read_bytes()).hexdigest() == expected, name
        gdir = tmp / "runtime"
        gdir.mkdir()
        greeter = adapt(image / base / "prepare-greeter").replace("/run/omarchy-three-stones", str(gdir))
        prepare_command = ["/usr/bin/sh", "-c", greeter]
        subprocess.run(prepare_command, env=env, check=True)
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
        # A changed layout or either shared asset must leave the native UI
        # untouched. Start each simulated build with the stock layout only.
        (gdir / "Splash.qml").unlink()
        (ui / "Splash.qml").write_bytes(stock)
        for name in FRAME:
            (ui / name).unlink()

        def check_fallback(component):
            if component != "greeter":
                subprocess.run(build_command, env=env, check=True, capture_output=True)
                assert (ui / "Splash.qml").read_bytes() == stock
                assert all(not (ui / name).exists() for name in FRAME)
            if component != "boot":
                subprocess.run(prepare_command, env=env, check=True, capture_output=True)
                assert not (gdir / "Splash.qml").exists()

        for component, names in (("boot", ["Splash.qml"]), ("greeter", ["Splash.qml"]), ("frame", FRAME)):
            for name in names:
                path = image / base / component / name
                before = path.read_bytes()
                path.write_bytes(before + b"changed")
                check_fallback(component)
                path.write_bytes(before)

        # Simulate OS drift. No visuals should override the stock handling.
        (image / base / "stock.sha256").write_text("0" * 64 + "  /dev/null\n")
        check_fallback("stock")
        assert launch(args).endswith(str(api["COVER"]))
        print("Three Stones staging, rollback, stock input and drift tests passed.")


if __name__ == "__main__":
    run()
