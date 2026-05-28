import os
from pathlib import Path
from datetime import datetime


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
    output_dir = Path(__file__).parent.parent / "output"
    output_dir.mkdir(exist_ok=True)
    return str(output_dir / f"{stem}_{timestamp}.{resolved_ext}")
