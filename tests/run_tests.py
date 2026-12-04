"""Run the AppTest regression checks without needing pytest."""

import importlib.util
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

TEST_FILE = Path(__file__).resolve().parent / "test_smarts.py"
spec = importlib.util.spec_from_file_location("test_smarts", TEST_FILE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

failures = 0
for name in sorted(n for n in dir(module) if n.startswith("test_")):
    try:
        getattr(module, name)()
        print(f"PASS {name}")
    except Exception as exc:
        failures += 1
        print(f"FAIL {name}: {type(exc).__name__}: {exc}")

sys.exit(1 if failures else 0)
