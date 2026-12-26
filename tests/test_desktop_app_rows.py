"""The Apps rows' Start and Stop buttons, run from the real desktop/plugin.js in node.

desktop_page_harness.mjs stands in for react, react/jsx-runtime and @hermes/plugin-sdk.
desktop_app_rows.mjs mounts the Coolifybrücke page against fixed route answers and asserts which buttons
each measured status class shows (milestone SS-1; the vocabulary comes from the SS-0 measurement on
the live instance), and that an app link (#/coolifybruecke?app=<uuid>) opens its row. Each case runs in its own node process, because the page keeps module state.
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
    "counts_running": "the summary counts the apps that run and names the stopped ones",
    "counts_stopped": "stopped apps are not called healthy, and the dot is not green",
    "unread_lists": "the summary, the chip and the empty widgets say what could not be checked, never the all-clear",
    "unread_beside_a_problem": "a found problem does not hide what could not be checked",
    "unread_environments": "apps whose environment Coolify did not name are listed under a header that says so",
    "unread_environments_in_a_pinned_widget": "a widget pinned to an environment says the names could not be checked",
    "not_read_yet": "a read whose turn has not come yet is named and is no warning",
    "vocabulary": "the classifier sorts every measured status into running, stopped or unknown",
    "buttons_running": "a running row shows Stop and no Start",
    "buttons_stopped": "a stopped row shows Start and no Stop",
    "buttons_unknown": "a row of unknown state shows neither Stop nor Start",
    "start_hidden_while_deploying": "a stopped row mid-deployment shows no Start",
    "live_state_stopped": "against the real measured state, the stopped staging row shows Start and no Stop",
    "live_state_running": "against the real measured state, the running staging row shows Stop and no Start",
    "tones": "a stopped row's dot shows stopped, an unhealthy running row's a warning",
    "link_opens_row": "#/coolifybruecke?app=<uuid> opens that row with its history and scrolls to it once",
    "link_clears_focus": "a link arriving while the page is open clears the attention filter that hid the row",
    "link_invalid_ignored": "an app value outside the uuid pattern, another path or an empty value opens nothing",
    "link_not_reopened_on_poll": "a closed linked row stays closed through polls; following the link again reopens it",
    "action_tones": "each row action wears its kind's colour, in its style too",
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
    work = tmp_path_factory.mktemp("coolify-app-rows")
    (work / "plugin.mjs").write_text(js, encoding="utf-8")
    (work / "actions.json").write_text(actions_json, encoding="utf-8")
    shutil.copy(HERE / "desktop_page_harness.mjs", work / "harness.mjs")
    shutil.copy(HERE / "desktop_app_rows.mjs", work / "cases.mjs")
    shutil.copy(HERE / "fixtures" / "ss3-live-state.json", work / "ss3-live-state.json")
    return node, work


def run_case(page_dir, case: str) -> dict:
    node, work = page_dir
    done = subprocess.run([node, "cases.mjs", case], capture_output=True, text=True, timeout=60, cwd=work)
    assert done.returncode == 0, done.stdout + done.stderr
    lines = [line for line in done.stdout.splitlines() if line.startswith("RESULT ")]
    assert len(lines) == 1, done.stdout + done.stderr
    return json.loads(lines[0][len("RESULT "):])


@pytest.mark.parametrize("case", list(CASES))
def test_app_rows(page_dir, case):
    result = run_case(page_dir, case)
    assert result["ok"] is True, f"{CASES[case]}: {result}"
