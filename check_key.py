"""
check_key.py — Utility script to verify Groq API key configuration
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).resolve().with_name(".env"), override=True)
key = os.getenv("GROQ_API_KEY", "").strip()
if len(key) >= 2 and key[0] == key[-1] and key[0] in {"'", '"'}:
    key = key[1:-1].strip()

print(f"Loaded: {bool(key and not any(character.isspace() for character in key))}")
