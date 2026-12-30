"""Replay saved trials offline using the original USB log checks."""
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root.parent / "usb-03"))
import verify

if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    verify.ROOT = root
    for tag, rounds in [("A1", 10), ("B1", 10), ("A2", 0)]:
        verify.replay(tag, rounds)
