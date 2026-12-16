"""Entry point for `python -m evals.ab_runner`."""

from __future__ import annotations

import sys

from evals.ab_runner.cli import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
