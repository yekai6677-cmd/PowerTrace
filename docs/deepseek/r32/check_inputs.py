"""Check the complete, extracted review packet before and after the review."""
from hashlib import sha256
from pathlib import Path


def check(root):
    root = root.resolve()
    manifest = root / "SHA256SUMS"
    actual = {}
    for path in root.rglob("*"):
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError(f"linked path: {path}")
        if path.is_file() and path != manifest:
            actual[path.relative_to(root).as_posix()] = sha256(path.read_bytes()).hexdigest()
    expected = {}
    for line in manifest.read_text("utf-8").splitlines():
        digest, name = line.split("  ", 1)
        if name in expected:
            raise ValueError(f"duplicate: {name}")
        expected[name] = digest
    if not expected or len(set(map(str.casefold, expected))) != len(expected):
        raise ValueError("empty or ambiguous manifest")
    changed = sorted(k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k))
    if changed:
        raise ValueError(f"missing, added or changed: {changed}")
    print("SHA256 OK:", len(expected), "files. Manifest SHA256:", sha256(manifest.read_bytes()).hexdigest())


if __name__ == "__main__":
    check(Path(__file__).parent)
