import os
import tempfile
from pathlib import Path

# Tests write their run history to a throwaway database, never to the user's output/ats.db.
os.environ["ATS_DB"] = str(Path(tempfile.mkdtemp(prefix="ats-test-")) / "ats.db")
