from __future__ import annotations

from plane_cli import __version__


def version_command() -> None:
    print(f"plane-cli {__version__}")
