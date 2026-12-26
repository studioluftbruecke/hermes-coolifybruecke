"""Alternating row striping and hover highlight across Coolifybrücke's Desktop tables.

desktop_page_harness.mjs stands in for react, react/jsx-runtime and @hermes/plugin-sdk.
desktop_table_rows.mjs mounts the real desktop/plugin.js against fixed route answers and checks
that the scoped stylesheet registers theme-safe translucent zebra striping + hover rules (and
removes them on dispose), and that every tabular list (Apps, Services & Databases, Pipelines,
Deployments, History, Quick actions, and Bulk confirm) alternates rows cleanly even across groups
and after filtering.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
PLUGIN_JS = ROOT / "desktop" / "plugin.js"
IMPORTS = ("@hermes/plugin-sdk", "react", "react/jsx-runtime")

CASES = {
    "group_headers": "each group's header has a unit and a tooltip, a line above it (not the first) and none below",
    "pipelines_header": "the Pipelines label is the same header, and the first group under it is set off",
    "sheet_registered_and_disposed": "scoped <style> adds theme-safe stripe and hover CSS on register and removes on dispose",
    "apps_and_services_databases_striping": "Apps per-env groups and Services/Databases alternate independently with status/buttons intact",
    "apps_striping_reindexes_on_filter": "filtering apps re-indexes visible rows so striping never collides",
    "deployments_table_striping": "Deployments table rows alternate cleanly and keep superseded opacity",
    "pipelines_table_striping": "Pipelines rows alternate cleanly",
    "history_rows_striping": "expanded deployment History rows alternate cleanly",
    "quick_actions_striping": "Quick actions rows alternate cleanly",
    "bulk_confirm_striping": "Bulk redeploy confirm rows alternate cleanly",
}


@pytest.fixture(scope="module")
def page_dir(tmp_path_factory, actions_json):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not on PATH")
    js = PLUGIN_JS.read_text(encoding="utf-8")
    for module in IMPORTS:
        assert f"from '{module}'" in js, f"desktop/plugin.js no longer imports {module}"
        js = js.replace(f"from '{module}'", "from './harness.mjs'")
    work = tmp_path_factory.mktemp("coolify-table-rows")
    (work / "plugin.mjs").write_text(js, encoding="utf-8")
    (work / "actions.json").write_text(actions_json, encoding="utf-8")
    shutil.copy(HERE / "desktop_page_harness.mjs", work / "harness.mjs")
    shutil.copy(HERE / "desktop_table_rows.mjs", work / "cases.mjs")
    return node, work


def run_case(page_dir, case: str) -> dict:
    node, work = page_dir
    done = subprocess.run([node, "cases.mjs", case], capture_output=True, text=True, timeout=60, cwd=work)
    assert done.returncode == 0, done.stdout + done.stderr
    lines = [line for line in done.stdout.splitlines() if line.startswith("RESULT ")]
    assert len(lines) == 1, done.stdout + done.stderr
    return json.loads(lines[0][len("RESULT "):])


@pytest.mark.parametrize("case", list(CASES))
def test_table_rows(page_dir, case):
    result = run_case(page_dir, case)
    assert result["ok"] is True, f"{CASES[case]}: {result}"
