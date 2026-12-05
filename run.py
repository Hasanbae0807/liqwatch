#!/usr/bin/env python3
"""Convenience launcher: python3 run.py [same flags as python3 -m liqwatch]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from liqwatch.__main__ import main  # noqa: E402

if __name__ == "__main__":
    main()
