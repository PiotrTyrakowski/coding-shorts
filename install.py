"""Install Coding Shorts from this checkout or the standalone archive."""

from pathlib import Path
import runpy

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parent / "skills/coding-shorts/scripts/setup.py"), run_name="__main__")
