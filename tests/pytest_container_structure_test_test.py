from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING

from pytest_container_structure_test.__main__ import main

if TYPE_CHECKING:
    import pytest


def test_main(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    assert capsys.readouterr().out.startswith("Arguments: ")


def test_console_script_help() -> None:
    result = subprocess.run(
        ["pytest-container-structure-test", "--help"],  # noqa: S607
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    # Windows prints the full path of the command.
    assert result.stdout.startswith("usage: ")
    assert "pytest-container-structure-test" in result.stdout
