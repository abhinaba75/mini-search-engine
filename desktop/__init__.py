"""MiniSearch Desktop: a native shell around the local search engine.

The desktop package deliberately owns only process, window and OS integration.
The search engine, contracts and FastAPI routes remain the source of truth.
"""

from __future__ import annotations

__all__ = ["__version__"]

__version__ = "1.1.2"
