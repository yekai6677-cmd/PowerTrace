"""Verify the snapshot before and after the test. Read-only."""
import hashlib
from pathlib import Path

root = Path(__file__).resolve().parent
files = (root / 'SHA256SUMS').read_text('utf8').splitlines()
for line in files:
    expected, name = line.split('  ', 1)
    path = (root / name).resolve()
    if root not in path.parents or not path.is_file():
        raise SystemExit('Missing or unexpected path: ' + name)
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit('Mismatch: ' + name)
    if name.startswith('RevE/hardware/'):
        print(actual, name)
print('OK:', len(files), 'SHA-256 checks')
