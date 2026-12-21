"""Use the revision editor meter with a separate reference-run evidence root."""
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from revisions import meter


if __name__ == "__main__":
    meter.HERE = HERE
    meter.main()
