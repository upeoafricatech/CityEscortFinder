"""Temporary mitigation for CVE-2026-137940 in disposable builds only."""

import json
import os
import sys
from datetime import UTC, datetime
from importlib.metadata import version
from importlib.util import find_spec
from pathlib import Path
from urllib.request import urlopen

PIN = "13.0.0"
MODULE = "PIL._imagingmath"


def strip_extension():
    if os.getenv("GITHUB_ACTIONS") != "true" and os.getenv("CEF_IMAGE_BUILD") != "1":
        raise SystemExit("Only for disposable CI runners and API image builds")
    spec = find_spec(MODULE)
    if not spec or not spec.origin or not spec.origin.endswith(".so"):
        raise SystemExit("Unexpected Pillow build")
    Path(spec.origin).unlink()


def check_exception():
    if datetime.now(UTC).date().isoformat() >= "2027-01-15":
        raise SystemExit("Pillow mitigation expired. Review the pin and restore the full audit.")
    with urlopen("https://pypi.org/pypi/pillow/json", timeout=20) as response:
        if json.load(response)["info"]["version"] != PIN:
            raise SystemExit("New Pillow release available. Review the pin and remove the exception.")


if __name__ == "__main__":
    if version("Pillow") != PIN:
        raise SystemExit("Review and remove the temporary ImageMath mitigation")
    if sys.argv[1:] == ["--strip"]:
        strip_extension()
    elif sys.argv[1:] == ["--check-exception"]:
        check_exception()
    else:
        raise SystemExit("Expected --strip or --check-exception")
    if find_spec(MODULE) is not None:
        raise SystemExit("Vulnerable native ImageMath extension present")
