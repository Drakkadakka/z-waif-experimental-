"""Standalone entry point for the browser bridge server.

Run with::

    python -m utils.browser_bridge_server --host 127.0.0.1 --port 8765

The app also starts this automatically when ``MODULE_BROWSER_BRIDGE=ON``.
"""

from __future__ import annotations

import argparse
from typing import List, Optional

from utils.browser_bridge import create_app


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Z-Waif browser bridge server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)

    app = create_app()
    app.run(host=args.host, port=args.port, threaded=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
