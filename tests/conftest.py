"""pytest configuration: add repo root to sys.path so webui.* imports resolve."""
import sys
from pathlib import Path

# repo root = tests/../
sys.path.insert(0, str(Path(__file__).parent.parent))
