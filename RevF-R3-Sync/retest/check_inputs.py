"""Run in the unpacked packet before and after the independent review."""
from hashlib import sha256
from pathlib import Path

root = Path(__file__).resolve().parent
manifest = root / "SHA256SUMS"
expected = {}
for line in manifest.read_text(encoding="utf-8").splitlines():
    digest, name = line.split("  ", 1)
    if name in expected or name == manifest.name:
        raise SystemExit("Duplicate or self-reference: " + name)
    expected[name] = digest

actual = {}
for path in root.rglob("*"):
    if path.is_symlink() or not path.resolve().is_relative_to(root):
        raise SystemExit("Unexpected link: " + str(path.relative_to(root)))
    if path.is_file() and path != manifest:
        actual[path.relative_to(root).as_posix()] = sha256(path.read_bytes()).hexdigest()

if actual != expected or not expected:
    for name in sorted(actual.keys() | expected.keys()):
        if actual.get(name) != expected.get(name):
            print("missing, extra or changed:", name)
    raise SystemExit("Input verification failed")
print("SHA256 OK:", len(actual), "files")
print("SHA256SUMS", sha256(manifest.read_bytes()).hexdigest())
for chip in ("U4", "U7"):
    for ext in ("bin", "hex"):
        name = f"RevF-R3-Sync/Images/{chip}-R3.{ext}"
        print(name, actual[name])
