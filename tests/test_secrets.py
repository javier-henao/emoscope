from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESEND_KEY = re.compile(r"re_[A-Za-z0-9_]{24,}")
ALLOWED_TEST_KEYS = {"re_test_only", "re_tu_key_completa"}


def test_tracked_files_do_not_contain_real_resend_keys():
    """Evita repetir el error de pegar una API key en .env.example."""
    tracked = subprocess.run(
        ["git", "ls-files"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    findings: list[str] = []
    for name in tracked:
        if name == "tests/test_secrets.py":
            continue
        path = ROOT / name
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for match in RESEND_KEY.findall(text):
            if match not in ALLOWED_TEST_KEYS:
                findings.append(f"{name}: posible API key de Resend")
    assert findings == []
