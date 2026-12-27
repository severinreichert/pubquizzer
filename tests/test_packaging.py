"""Sanity checks for the packaging setup (step 7).

The release workflow smoke-tests the packaged binary with ``--version``;
these tests keep that command and the packaging files honest without running
PyInstaller (far too heavy for the unit suite).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_cli_version_command_works():
    # the exact command the CI smoke test runs against the packaged binary
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    proc = subprocess.run(
        [sys.executable, "-m", "pubquizzer", "--version"],
        capture_output=True,
        text=True,
        cwd=ROOT,
        env=env,
    )
    assert proc.returncode == 0
    assert "Pubquizzer" in proc.stdout


def test_packaging_files_present():
    assert (ROOT / "packaging" / "entry.py").is_file()
    spec = (ROOT / "packaging" / "pubquizzer.spec").read_text(encoding="utf-8")
    # both layouts, per the step 7 decision
    assert "PUBQUIZZER_ONEFILE" in spec
    assert "COLLECT" in spec


def test_appimage_desktop_entry_points_at_the_binary():
    desktop = (ROOT / "packaging" / "linux" / "pubquizzer.desktop").read_text(
        encoding="utf-8"
    )
    assert "Exec=pubquizzer" in desktop
    assert "Name=Pubquizzer" in desktop
