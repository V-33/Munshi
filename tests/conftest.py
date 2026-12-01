import os

os.environ.setdefault("MUNSHI_LLM_MODE", "replay")  # tests never call a live model
os.environ.setdefault("MUNSHI_RETRY_WAITS", "")  # no waiting in tests
