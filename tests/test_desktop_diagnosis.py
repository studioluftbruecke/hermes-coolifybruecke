"""What the page says when the build log of a failed deploy cannot be read: the real reason and a next
step that fits it, never "no token may read build logs" for another failure.

Each answer comes from the plugin's own POST /diagnose route against a Coolify that fails in one
way. desktop_diagnosis.mjs shows it on the real desktop/plugin.js in node.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import urllib.error
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
IMPORTS = ("@hermes/plugin-sdk", "react", "react/jsx-runtime")
NO_RIGHT = "No configured token may read build logs"
UUID = "dep-failed-1"
LOGS = json.dumps([{"command": None, "output": "ERROR: no space left on device", "type": "stderr", "hidden": False}])

HOLDS, LACKS = (404, {"message": "Not found."}), (403, {"message": "Missing required permissions: read:sensitive"})
REJECTED = (401, {"message": "Unauthenticated."})
LIMITED = (429, {"message": "Too Many Attempts."})
BROKEN = (500, {"message": "Server Error"})
BAD_GATEWAY = (502, "<html><head><title>502 Bad Gateway</title></head></html>")
# What a proxy says in front of a stopped Coolify; Coolify's own API answers a 404 in JSON.
PROXY_404_TEXT = (404, "404 page not found")
PROXY_404_PAGE = (404, "<html>\r\n<head><title>404 Not Found</title></head></html>")
PROXY_403_PAGE = (403, "<html><head><title>403 Forbidden</title></head></html>")
PROXY_429_PAGE = (429, "<!DOCTYPE html><html><head><title>429 Too Many Requests</title></head></html>")

# case: (what the rights check for read:sensitive answers, what the deployment answers,
#        words the page must show, whether another try can help)
CASES = {
    "no_right": (LACKS, None, [NO_RIGHT, "copy the whole log"], False),
    "down": (OSError, OSError, ["Coolify could not be reached", "Connection refused", "try again"], True),
    "down_after_the_check": (HOLDS, OSError, ["Coolify could not be reached", "Connection refused", "try again"], True),
    "rejected": (REJECTED, None, ["Coolify rejected the token", "Settings", "try again"], True),
    "limited": (LIMITED, None, ["Coolify is limiting API requests", "try again in 30 s"], True),
    "limited_after_the_check": (HOLDS, LIMITED, ["Coolify is limiting API requests", "try again in 30 s"], True),
    "broken": (BROKEN, None, ["Coolify answered with an error", "Server Error", "Try again"], True),
    "broken_after_the_check": (HOLDS, BROKEN, ["Coolify answered with an error", "Server Error", "Try again"], True),
    "proxy_page": (BAD_GATEWAY, None, ["Coolify answered with an error", "HTTP 502", "Try again"], True),
    "proxy_404_text": (PROXY_404_TEXT, PROXY_404_TEXT, ["Coolify could not be reached", "HTTP 404", "try again"], True),
    "proxy_404_page": (PROXY_404_PAGE, PROXY_404_PAGE, ["Coolify could not be reached", "HTTP 404", "try again"], True),
    "proxy_404_after_the_check": (HOLDS, PROXY_404_TEXT, ["Coolify could not be reached", "HTTP 404"], True),
    "proxy_403_page": (PROXY_403_PAGE, None, ["Coolify could not be reached", "HTTP 403"], True),
    "proxy_429_page": (PROXY_429_PAGE, None, ["Coolify is limiting API requests", "try again in 30 s"], True),
    "read_missing": (HOLDS, (403, {"message": "Missing required permissions: read"}),
                     ["Missing required permissions: read"], True),
    "not_found": (HOLDS, (404, {"message": "Deployment not found."}), ["did not find this deployment"], True),
    "no_log": (HOLDS, (200, {"status": "failed", "logs": None}), ["has no log for this deployment"], True),
}


def coolify(client, bogus, right, deployment):
    def answer(method, url, headers, body, timeout):
        if url.endswith(f"/applications/{bogus}"):
            said = HOLDS if right in (HOLDS, LACKS) else right
        else:
            said = right if url.endswith("/logs") else deployment
        if said is OSError:
            raise urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))
        status, payload = said
        body = payload if isinstance(payload, str) else json.dumps(payload)
        return client.HttpResponse(status, body.encode(), "application/json", {"Retry-After": "30"})
    return answer


@pytest.fixture
def show(kit, tmp_path):
    """Run the page once per answer: show(name, status, body) -> what the page says."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not on PATH")
    js = (ROOT / "desktop" / "plugin.js").read_text(encoding="utf-8")
    for module in IMPORTS:
        js = js.replace(f"from '{module}'", "from './harness.mjs'")
    (tmp_path / "plugin.mjs").write_text(js, encoding="utf-8")
    shutil.copy(HERE / "desktop_page_harness.mjs", tmp_path / "harness.mjs")
    shutil.copy(HERE / "desktop_diagnosis.mjs", tmp_path / "cases.mjs")
    readable = route(kit, HOLDS, (200, {"status": "failed", "logs": LOGS}))

    def run(status, body):
        answers = {"case": {"status": status, "body": body}, "readable": {"status": readable[0], "body": readable[1]}}
        (tmp_path / "answers.json").write_text(json.dumps(answers), encoding="utf-8")
        done = subprocess.run([node, "cases.mjs", "case"], capture_output=True, text=True, timeout=60, cwd=tmp_path)
        assert done.returncode == 0, done.stdout + done.stderr
        return json.loads(done.stdout.split("RESULT ", 1)[1])
    return run


def route(kit, right, deployment, *, url=None, token="tok"):
    settings = kit.settings() if url is None else kit.settings(url)
    return kit.plugin.api_diagnose(settings, {"COOLIFYBRUECKE_TOKEN": token}.get, {"deployment_uuid": UUID},
                                   transport=coolify(kit.client, kit.caps.BOGUS_UUID, right, deployment))


@pytest.mark.parametrize("case", list(CASES))
def test_the_page_states_why_the_log_could_not_be_read(kit, show, case):
    right, deployment, words, retry = CASES[case]
    seen = show(*route(kit, right, deployment))

    for word in words:
        assert word in seen["text"], seen
    assert (NO_RIGHT in seen["text"]) is (case == "no_right"), seen
    assert "<html" not in seen["text"].lower() and "<title" not in seen["text"], seen
    assert "coolify_diagnose" not in seen["text"] and "log_text" not in seen["text"], seen  # words for the agent
    assert seen["paste"], seen
    if retry:
        assert seen["sent"] == [{"deployment_uuid": UUID}] * 2 and "log read from Coolify" in seen["after"], seen


def test_a_missing_token_points_to_the_settings(kit, show):
    seen = show(*route(kit, HOLDS, None, token=None))
    assert "No Coolify token set" in seen["text"] and NO_RIGHT not in seen["text"] and seen["paste"], seen


def test_a_rejected_second_token_is_not_called_a_missing_right(kit, show):
    answers = {tok: coolify(kit.client, kit.caps.BOGUS_UUID, right, None)
               for tok, right in {"tok-a": LACKS, "tok-r": REJECTED}.items()}
    seen = show(*kit.plugin.api_diagnose(
        kit.settings(), {"COOLIFYBRUECKE_TOKEN": "tok-a", "COOLIFYBRUECKE_READ_TOKEN": "tok-r"}.get,
        {"deployment_uuid": UUID},
        transport=lambda *call: answers[call[2]["Authorization"].removeprefix("Bearer ")](*call)))
    assert "Coolify rejected the read-only token" in seen["text"] and NO_RIGHT not in seen["text"], seen


@pytest.mark.parametrize("extra", [{}, {"message": "Words for the agent: call coolify_diagnose with log_text."}])
def test_an_error_the_page_does_not_know_is_not_called_a_missing_right(show, extra):
    """The server half can be older or newer than the page."""
    seen = show(200, {"ok": False, "error": "teapot", "paste_instead": True, **extra})
    assert "The build log could not be read from Coolify (teapot)" in seen["text"], seen
    assert NO_RIGHT not in seen["text"] and "coolify_diagnose" not in seen["text"], seen
    assert seen["retry"] and seen["paste"], seen


@pytest.mark.parametrize("case", list(CASES))
def test_the_agent_hears_the_same_reason_and_next_step(kit, case):
    right, deployment, words, _ = CASES[case]
    status, answer = route(kit, right, deployment)
    assert status == 200 and answer["paste_instead"] is True
    for word in words:
        assert word in answer["message"], answer
    assert "<html" not in answer["message"].lower() and "<title" not in answer["message"], answer
    assert ("read:sensitive" in answer["message"]) is (case == "no_right"), answer


def test_a_login_in_an_address_is_never_shown(kit):
    with pytest.raises(ValueError) as refused:
        kit.client.normalize_base_url("https://admin:made-up-word@coolify.example.test")
    assert "made-up-word" not in str(refused.value) and "user name or password" in str(refused.value)
    shown = kit.client.redirect_target({"Location": "https://admin:made-up-word@login.example.test/start?x=1"})
    assert shown == "https://login.example.test/start"


def test_only_the_api_reads_a_text_404_as_unreachable(kit):
    """The MCP endpoint answers 404 while it is switched off, and the release feed is not Coolify at all."""
    kinds, said = kit.client.ErrorKind, {}

    def transport(method, url, headers, body, timeout):
        return kit.client.HttpResponse(404, said["body"], "text/html", {})
    client = kit.client.CoolifyClient("https://coolify.example.test", "tok", transport=transport)
    calls = {"api": lambda: client.post("/deploy"), "mcp": lambda: client.mcp_call("initialize"),
             "feed": lambda: kit.client.fetch_public_json("https://feed.example.test/v.json", transport=transport)}

    def error(call):
        with pytest.raises(kit.client.CoolifyError) as raised:
            calls[call]()
        return raised.value
    said["body"] = b"404 page not found"
    assert error("api").kind is kinds.UNREACHABLE and error("api").sent is False
    assert error("mcp").kind is kinds.NOT_FOUND and error("feed").kind is kinds.NOT_FOUND
    said["body"] = b'{"message": "Not found."}'
    assert error("api").kind is kinds.NOT_FOUND
