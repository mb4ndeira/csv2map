import contextlib
import os
import threading
import time
from pathlib import Path
from datetime import datetime


@contextlib.contextmanager
def spinner(msg: str):
    """Context manager that prints a spinner + elapsed time while work runs."""
    frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
    stop = threading.Event()
    t0 = time.monotonic()

    def _spin():
        i = 0
        while not stop.wait(0.12):
            elapsed = time.monotonic() - t0
            print(f"\r{frames[i % len(frames)]}  {msg} ({elapsed:.0f}s)", end="", flush=True)
            i += 1

    t = threading.Thread(target=_spin, daemon=True)
    t.start()
    try:
        yield
    finally:
        stop.set()
        t.join()
        elapsed = time.monotonic() - t0
        print(f"\r✓  {msg} ({elapsed:.1f}s)          ")


def load_dotenv(path=".env"):
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    except FileNotFoundError:
        pass


def make_output_path(input_path: str, ext: str = None) -> str:
    """Build a timestamped output path. ext defaults to the input file's extension."""
    p = Path(input_path)
    stem = p.stem
    resolved_ext = ext or p.suffix.lstrip(".")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    cwd = Path.cwd()
    output_dir = cwd / "data" / "output" if (cwd / "data").is_dir() else cwd / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    return str(output_dir / f"{stem}_{timestamp}.{resolved_ext}")
