"""py2app entry script.

The filename is intentional: py2app derives the application bundle name from
the main script, and the release workflow expects ``MiniSearch.app``.
"""

from __future__ import annotations

import sys
from pathlib import Path

# py2app executes this file as a script; make the repository package importable
# when the build is launched from a checkout rather than an installed wheel.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from desktop.app import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
