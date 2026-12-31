"""A fake program for a test, as a hard link to the one copy that the tests keep of each content.

macOS checks an executable file at its first start, one file at a time for the whole Mac: about 0.25 s with a new file, and
0.01 s with a known one. Keep the content the same in each test: read the folder of the test from the environment."""
import hashlib
import os
import tempfile
from pathlib import Path

STORE = Path(tempfile.gettempdir()) / f"macstudio-local-llm-fakes-{os.getuid()}"


def fake(path, text):
    """Write the program `path`. Nobody can write to it, because the other tests use the same file: to change it, delete it first."""
    STORE.mkdir(mode=0o700, exist_ok=True)
    kept = STORE / hashlib.sha256(text.encode()).hexdigest()
    if not kept.exists():
        new = STORE / f"{kept.name}.{os.getpid()}"
        new.write_text(text)
        new.chmod(0o555)
        new.replace(kept)      # complete at once, for the tests of the other processes
    os.link(kept, path)
