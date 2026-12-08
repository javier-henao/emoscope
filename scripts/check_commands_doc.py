"""Verifica que docs/COMANDOS.md cubra targets, scripts, extras y endpoints."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "COMANDOS.md"
MAKEFILE = ROOT / "Makefile"
PYPROJECT = ROOT / "pyproject.toml"
OPENAPI = ROOT / "docs" / "openapi.json"


def make_targets() -> list[str]:
    """Extrae los targets declarados en el Makefile."""
    targets: list[str] = []
    for line in MAKEFILE.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([a-zA-Z0-9_-]+):", line)
        if match and match.group(1) not in targets:
            targets.append(match.group(1))
    return targets


def extras() -> list[str]:
    """Lee los extras declarados en pyproject.toml."""
    data = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    return sorted(data.get("project", {}).get("optional-dependencies", {}))


def endpoints() -> list[str]:
    """Lee las rutas publicadas en docs/openapi.json."""
    import json

    schema = json.loads(OPENAPI.read_text(encoding="utf-8"))
    return sorted(schema.get("paths", {}))


def main() -> int:
    """Compara el documento con la realidad del proyecto."""
    text = DOC.read_text(encoding="utf-8")
    findings: list[str] = []
    for target in make_targets():
        pattern = rf"(?<![\w-])make {re.escape(target)}(?![\w-])"
        if re.search(pattern, text) is None:
            findings.append(f"Falta el target `make {target}`")
    for script in sorted((ROOT / "scripts").glob("*.py")):
        if re.search(rf"(?<![\w/])scripts/{re.escape(script.name)}(?![\w.])", text) is None:
            findings.append(f"Falta el script `scripts/{script.name}`")
    for extra in extras():
        if f"--extra {extra}" not in text:
            findings.append(f"Falta el extra `--extra {extra}`")
    endpoint_text = re.sub(r"https?://[^/\s]+", "", text)
    for endpoint in endpoints():
        pattern = rf"(?<![\w/]){re.escape(endpoint)}(?![\w/])"
        if re.search(pattern, endpoint_text) is None:
            findings.append(f"Falta el endpoint `{endpoint}`")
    from emoscope.config import Settings

    env_vars = {f"EMOSCOPE_{name.upper()}" for name in Settings.model_fields}
    env_vars.update(
        {
            "EMOSCOPE_API_URL",
            "MLFLOW_TRACKING_URI",
            "MLFLOW_DISABLE_AGENT_HINT",
            "GGA_PROVIDER",
        }
    )
    for variable in sorted(env_vars):
        if variable not in text:
            findings.append(f"Falta la variable `{variable}`")

    if findings:
        print("docs/COMANDOS.md está desactualizado:")
        for item in findings:
            print(f"  - {item}")
        return 1
    print("docs/COMANDOS.md cubre targets, scripts, extras y endpoints.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
