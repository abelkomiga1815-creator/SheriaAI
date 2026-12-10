import os
import sys
import tempfile
from pathlib import Path

# Offline, deterministic settings for the test-suite (must be set before the app is imported).
os.environ.setdefault("EMBEDDING_PROVIDER", "hash")
os.environ.setdefault("LLM_PROVIDER", "mock")
os.environ.setdefault("SIMILARITY_FLOOR", "0.0")
os.environ.setdefault("MIN_RELEVANCE", "0.05")
os.environ.setdefault("JWT_SECRET", "test-secret-test-secret-test-secret")
os.environ.setdefault("STORAGE_DIR", tempfile.mkdtemp(prefix="sheria-test-"))
if os.getenv("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
