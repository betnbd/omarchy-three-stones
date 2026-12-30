#!/usr/bin/python3 -I
"""Interrupt real file operations in disposable roots. Never touch system services."""

import os
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "boot/install.py"
STOPPED = 86


def interrupt(api, root, stage, phase, victim):
    """Exit the child without running exception handlers or finally blocks."""
    bindings = api["BINDINGS"]
    original_move = api["publish_path"]
    original_unlink = Path.unlink

    def move(source, target):
        original_move(source, target)
        if phase == "publish" and target == root / victim:
            os._exit(STOPPED)

    def unlink(path, *args, **kwargs):
        original_unlink(path, *args, **kwargs)
        if phase != "publish" and victim and path == root / victim:
            os._exit(STOPPED)

    def rebuild():
        if phase == "rollback" and (root / bindings[-1]).exists():
            raise RuntimeError("simulated initial rebuild failure")
        assert not any(os.path.lexists(root / path) for path in bindings)
        if victim is None:
            os._exit(STOPPED)
        (root / "stock-built").touch()

    with patch.object(Path, "unlink", unlink), patch.dict(
        api["publish"].__globals__, publish_path=move
    ):
        if phase == "remove":
            api["remove"](root, rebuild)
        else:
            api["publish"](root, stage, rebuild)


def exercise(api, root, stage, paths, phase, victim):
    root.mkdir()
    tool = root / api["INSTALLER"]
    receipt = root / api["MANIFEST"]
    if phase == "remove":
        api["publish"](root, stage, lambda: None)
        api = runpy.run_path(str(tool))
    child = os.fork()
    if child == 0:
        try:
            with open(os.devnull, "w") as quiet:
                os.dup2(quiet.fileno(), 2)
            interrupt(api, root, stage, phase, victim)
        finally:
            os._exit(1)  # The selected interruption point must be reached.
    _, status = os.waitpid(child, 0)
    assert os.waitstatus_to_exitcode(status) == STOPPED, (phase, victim)

    live = {name for name in paths if os.path.lexists(root / name)}
    if live:
        # The checkout is needed only if just the final receipt remains.
        if tool.exists():
            api = runpy.run_path(str(tool))
        else:
            assert live == {api["MANIFEST"]}
            api = runpy.run_path(str(SOURCE))
        assert receipt.exists()
        personal = root / api["BASE"] / "unrelated"
        personal.write_bytes(b"keep")
        for name in api["BINDINGS"]:
            if name not in live:
                continue
            changed = root / name
            original = changed.read_bytes()
            changed.write_bytes(b"independent edit")
            try:
                api["remove"](root, lambda: sys.exit("rebuilt with a modified file"))
            except RuntimeError:
                pass
            else:
                raise AssertionError("accepted an independently modified file")
            assert changed.read_bytes() == b"independent edit"
            assert all(os.path.lexists(root / p) for p in live)
            changed.write_bytes(original)
            break

        def rebuild():
            assert not any(os.path.lexists(root / p) for p in api["BINDINGS"])
            (root / "stock-built").touch()

        api["remove"](root, rebuild)
        assert personal.read_bytes() == b"keep"
    assert (root / "stock-built").exists()
    assert not any(os.path.lexists(root / p) for p in paths)


def main():
    if os.geteuid() == 0 or not __debug__:
        raise SystemExit("Run as an ordinary user with Python assertions enabled")
    api = runpy.run_path(str(SOURCE))
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        stage = tmp / "stage"
        api["stage"](stage, os.getuid())
        paths = list(api["inventory"](stage))
        cases = [("publish", name) for name in api["BINDINGS"]]
        for phase in ("remove", "rollback"):
            cases.extend((phase, name) for name in [*paths, None])
        for n, (phase, victim) in enumerate(cases):
            exercise(api, tmp / str(n), stage, paths, phase, victim)
        print(f"Passed {len(cases)} interrupted installation, removal and rollback cases.")


if __name__ == "__main__":
    main()
