"""Local data paths; external data directories are never added to the Python import path."""
import os
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parent
REVIEW_MANIFEST = SOURCE_ROOT / "reviewed_evidence_v12.json"

def knowledge_root():
    # JJ_V11_KB is the environment variable used by the earlier desktop distribution.
    return Path(os.environ.get("JINGWEI_KB_DIR") or os.environ.get("JJ_V11_KB") or SOURCE_ROOT).expanduser().resolve()
