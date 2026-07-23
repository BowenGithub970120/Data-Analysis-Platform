"""Write the test file to disk using Python script."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

# Read the test file content from a second source
# This script will be used to bootstrap the full test file generation
path = str(Path(__file__).resolve().parent / "test_services_sktime_boost.py")
with open(path) as f:
    content = f.read()
    print(f"Current file length: {len(content)} chars, {len(content.splitlines())} lines")
