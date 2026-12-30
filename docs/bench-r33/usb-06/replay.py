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
    for tag, rounds in [("A1", 10), ("B1", 10), ("A2", 100), ("B2", 100)]:
        verify.replay(tag, rounds)
        states = []
        for line in (root / f"{tag}.txt").read_text(encoding="utf8").splitlines():
            if " y -> SYNC," in line:
                state = line.split(",")[1:3]
                if not states or states[-1] != state:
                    states.append(state)
                    print(line.split()[0], "SYNC level/seen", *state)
