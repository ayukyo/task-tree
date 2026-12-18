"""Contract checks for distributable package metadata that do not require building."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_package_declares_spdx_license_and_explicit_license_file() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")

    assert re.search(r'(?m)^license = "Apache-2\.0"$', pyproject)
    assert re.search(r'(?m)^license-files = \["LICENSE"\]$', pyproject)
    assert 'license = { text = "Apache-2.0" }' not in pyproject
    assert "License :: OSI Approved :: Apache Software License" not in pyproject


def test_package_declares_a_pep_639_capable_hatchling_floor() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'(?m)^requires = \["hatchling>=(\d+)\.(\d+)"\]$', pyproject)

    assert match is not None
    assert (int(match.group(1)), int(match.group(2))) >= (1, 26)
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "Apache License" in license_text
    assert "Version 2.0, January 2004" in license_text
