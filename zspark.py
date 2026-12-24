#!/usr/bin/env python3
"""Console entrypoint for ZSpark."""
import sys
from pathlib import Path

if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from zspark.cli import main
    sys.exit(main())
