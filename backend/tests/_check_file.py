"""Write the test file to disk using Python script."""

import sys

sys.path.insert(0, r"c:\Users\Scarcity\Desktop\art-supabase-pro-master")

# Read the test file content from a second source
# This script will be used to bootstrap the full test file generation
path = r"c:\Users\Scarcity\Desktop\art-supabase-pro-master\backend\tests\test_services_sktime_boost.py"
with open(path) as f:
    content = f.read()
    print(f"Current file length: {len(content)} chars, {len(content.splitlines())} lines")
