"""Parse `.evolune/gate.yml` (or JSON).

The Action reads the file from the pull request's base branch through the
API (`parse_rules`), never from the checkout, which holds the pull request's
own copy. `load_rules` reads a local file, for tools and tests.

PyYAML is on every GitHub-hosted runner's system Python. Where it is not,
the file may be JSON, or the Action installs PyYAML quietly on first use.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys


def _load_yaml_module():
    try:
        import yaml  # type: ignore
        return yaml
    except ImportError:
        pass
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "pyyaml"],
                       check=True, capture_output=True)
        import yaml  # type: ignore
        return yaml
    except Exception:
        return None


def load_rules(path: str) -> dict | None:
    """The rules dict from a local file, or None when it is absent."""
    if not path or not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return parse_rules(f.read(), path)


def parse_rules(text: str | None, path: str) -> dict | None:
    """The rules dict, or None when the text is empty or unreadable. A
    `gate:` top-level key is unwrapped so the file can sit beside other
    Evolune settings."""
    if not text:
        return None
    data = None
    if path.endswith(".json"):
        try:
            data = json.loads(text)
        except ValueError:
            return None
    else:
        yaml = _load_yaml_module()
        if yaml is None:
            try:
                data = json.loads(text)
            except ValueError:
                print("::warning::evolune-gate: PyYAML unavailable and the rules file is not JSON; using defaults")
                return None
        else:
            try:
                data = yaml.safe_load(text)
            except Exception:
                print(f"::warning::evolune-gate: could not parse {path}; using defaults")
                return None
    if isinstance(data, dict) and isinstance(data.get("gate"), dict):
        data = data["gate"]
    return data if isinstance(data, dict) else None
