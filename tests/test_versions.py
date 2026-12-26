"""One version, plugin.yaml's: every other place that states it says the same. Hermes also re-imports the
page's server code after an update only when a file inside `dashboard/` changed, and manifest.json's
version is the one that changes with every release.
"""

import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _found(path: str, pattern: str) -> str:
    match = re.search(pattern, (ROOT / path).read_text(encoding="utf-8"), re.M)
    assert match, f"{path} states no version"
    return match.group(1)


VERSION = _found("plugin.yaml", r'^version: "([^"]+)"$')


def test_the_dashboard_manifest_states_the_version():
    assert json.loads((ROOT / "dashboard" / "manifest.json").read_text(encoding="utf-8"))["version"] == VERSION


@pytest.mark.parametrize("path, pattern", [
    ("README.md", r"^Version (\d+\.\d+\.\d+)\. MIT\."),
    ("skills/coolifybruecke/SKILL.md", r"^version: (\S+)$"),
    ("CHANGELOG.md", r"\A# Changelog\n\n## (\S+)$"),
    ("desktop/plugin.js", r"^const VERSION = '([^']+)'$"),
])
def test_every_other_place_states_the_same_version(path, pattern):
    assert _found(path, pattern) == VERSION
