"""The website version of AUTOPSY X on Vercel. It serves the same pages as app.py, with rules only.

app.py sees Vercel's VERCEL setting and then ignores AI models, so no key is ever used for visitors.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import app
