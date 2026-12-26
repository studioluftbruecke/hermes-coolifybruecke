"""One Coolify read fails while the others answer. What that read would have shown is "could not check",
in the alert job, the overview and the page's snapshot: never "Recovered", never the all-clear, and no
second alert once the read works again.
"""

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from partial_fakes import Coolify, overview, served, tick  # noqa: E402

FAILED = "✗ app-20 (staging) failed its last deploy → Roll back"


def _down(coolify):
    coolify.failing, coolify.server = set(), {"is_reachable": False, "is_usable": True}


def _sick_service(coolify):
    coolify.failing, coolify.services = set(), {"wiki": "running:unhealthy"}


def _full_disk(coolify):
    coolify.failing, coolify.disk = set(), 97.0


CASES = {
    "apps": (lambda c: None, "/applications", "app-20 (staging) failed its last deploy", 1),
    "deploy lists": (lambda c: None, "mcp", "app-20 (staging) failed its last deploy", 1),
    "servers": (_down, "/servers", "Server main is not reachable", 1),
    "services": (_sick_service, "/services", "wiki (staging) is running:unhealthy", 2),
    "server stats": (_full_disk, "metrics", "main at disk 97 %", 2),
}


@pytest.mark.parametrize("prepare, source, title, runs", CASES.values(), ids=CASES)
def test_a_failed_read_neither_recovers_an_open_item_nor_announces_it_again(tmp_path, prepare, source, title, runs):
    coolify = Coolify()
    prepare(coolify)
    said = [tick(coolify, tmp_path) for _ in range(runs)]
    assert said[:-1] == [[]] * (runs - 1) and len(said[-1]) == 1 and title in said[-1][0]
    coolify.broken = {source}
    assert tick(coolify, tmp_path) == []
    coolify.broken = set()
    assert [tick(coolify, tmp_path) for _ in range(3)] == [[], [], []]


@pytest.mark.parametrize("source, repair", [("/applications", lambda c: c.failing.clear()),
                                            ("/servers", lambda c: c.server.update(is_reachable=True))])
def test_a_real_recovery_is_still_announced_once_the_read_works(tmp_path, source, repair):
    coolify = Coolify()
    coolify.server["is_reachable"] = False
    assert len(tick(coolify, tmp_path)) == 2
    coolify.broken = {source}
    repair(coolify)
    held = "Server main" if source == "/servers" else "app-20"
    assert not any(held in line for line in tick(coolify, tmp_path))
    coolify.broken = set()
    (line,) = [x for x in tick(coolify, tmp_path) if held in x]
    assert line.startswith("✓ Recovered: ")


def test_a_failed_read_does_not_restart_the_two_runs_an_unhealthy_app_needs(tmp_path):
    coolify = Coolify(failing=())
    coolify.apps["app-03"] = "running:unhealthy"
    assert tick(coolify, tmp_path) == []
    coolify.broken = {"/applications"}
    assert tick(coolify, tmp_path) == []
    coolify.broken = set()
    assert tick(coolify, tmp_path) == ["✗ app-03 (staging) is running:unhealthy → Restart"]


def test_a_read_that_keeps_failing_is_announced_and_its_return_too(tmp_path):
    coolify = Coolify(failing=())
    assert tick(coolify, tmp_path) == []
    coolify.broken = {"/applications"}
    assert tick(coolify, tmp_path) == []
    assert tick(coolify, tmp_path) == ["! Could not check apps (GET /applications: Server Error)"]
    assert tick(coolify, tmp_path) == []
    coolify.broken = set()
    assert [tick(coolify, tmp_path) for _ in range(3)] == [[], ["✓ Checked again: apps"], []]


def test_a_rejected_read_only_token_recovers_nothing(tmp_path):
    """The plugin then reads with the limited API token, which does not see the server or most apps."""
    coolify = Coolify()
    coolify.server["is_reachable"] = False
    scoped = [403, {"message": "This token is limited to selected projects."}]
    coolify.answers[("/servers", "tok")] = scoped
    coolify.answers[("/applications", "tok")] = [200, [{"uuid": "app-01", "name": "app-01", "environment_id": 1,
                                                        "status": "running:healthy"}]]
    both = {"action": "tok", "read": "tok-read"}
    assert len(tick(coolify, tmp_path, **both)) == 2
    coolify.answers[("/servers", "tok-read")] = [401, {"message": "Unauthenticated."}]
    assert tick(coolify, tmp_path, **both) == []
    assert "NEEDS YOU: nothing." not in overview(coolify, **both)
    assert "what the read-only token sees" in overview(coolify, **both)
    del coolify.answers[("/servers", "tok-read")]
    assert tick(coolify, tmp_path, **both) == []


@pytest.mark.parametrize("source, what", [("/applications", "apps"), ("/servers", "servers"), ("/services", "services"),
                                          ("/databases", "databases"), ("/deployments", "running deploys"),
                                          ("mcp", "the last deploy of 15 apps"), ("metrics", "server stats of main")])
def test_the_overview_and_the_page_say_what_could_not_be_checked(source, what):
    coolify = Coolify(failing=())
    coolify.disk = 10.0
    assert "NEEDS YOU: nothing. No app is failing, no server is down." in overview(coolify)
    coolify.broken = {source}
    text = overview(coolify)
    assert "NEEDS YOU: nothing found, but not everything could be checked." in text and f"- {what}: " in text
    assert "Server Error" in text
    assert what in [u["what"] for u in served(coolify)["unchecked"]]


def test_an_answer_that_is_no_list_is_a_failed_read():
    coolify = Coolify(failing=())
    for path in ("/applications", "/servers"):
        coolify.answers = {path: [200, {"message": "ok"}]}
        assert "NEEDS YOU: nothing found, but not everything" in overview(coolify)


def test_a_setup_without_the_mcp_server_keeps_its_all_clear_once_every_app_was_read(tmp_path):
    coolify = Coolify(apps=8, failing=())
    coolify.mcp_off = True
    assert "NEEDS YOU: nothing. No app is failing" in overview(coolify)
    assert [tick(coolify, tmp_path) for _ in range(3)] == [[], [], []]


def test_apps_whose_turn_has_not_come_yet_are_named_but_are_no_alert(tmp_path):
    """Without MCP the plugin reads ten histories per round, so 25 apps take three rounds."""
    coolify = Coolify(failing=())
    coolify.mcp_off = True
    assert "- the last deploy of 15 apps: not read yet" in overview(coolify)
    assert [tick(coolify, tmp_path) for _ in range(3)] == [[], [], []]


def test_a_token_that_cannot_read_servers_claims_nothing_about_them():
    coolify = Coolify(failing=())
    coolify.answers["/servers"] = [403, {"message": "This token is limited to selected projects."}]
    text = overview(coolify)
    assert "no server is down" not in text and "NEEDS YOU: nothing. No app this token sees is failing." in text


BOTH = {"action": "tok", "read": "tok-read"}
ERROR = [500, {"message": "Server Error"}]
NO_READ = [403, {"message": "Missing required permissions: read"}]
LIMITED = [403, {"message": "This token is limited to selected projects."}]


def _limited(coolify, token, apps=("app-01",)):
    """Make this token see no server, and of the apps only these."""
    coolify.answers[("/servers", token)] = LIMITED
    coolify.answers[("/applications", token)] = [200, [
        {"uuid": u, "name": u, "environment_id": 1, "status": "running:healthy"} for u in apps]]


@pytest.mark.parametrize("failing", [{"/servers": ERROR, "/applications": ERROR}, {"/servers": NO_READ},
                                     {"/servers": NO_READ, "/applications": NO_READ}, {"/servers": [200, {}]}],
                         ids=["500 on both", "no read right", "no read right on both", "no list"])
def test_a_read_only_token_that_fails_recovers_nothing(tmp_path, failing):
    coolify = Coolify()
    coolify.server["is_reachable"] = False
    _limited(coolify, "tok")
    assert len(tick(coolify, tmp_path, **BOTH)) == 2
    for path, payload in failing.items():
        coolify.answers[(path, "tok-read")] = payload
    assert tick(coolify, tmp_path, **BOTH) == []
    assert "nothing. No app" not in overview(coolify, **BOTH)
    assert served(coolify, **BOTH)["unchecked"]
    for path in failing:
        del coolify.answers[(path, "tok-read")]
    assert [tick(coolify, tmp_path, **BOTH) for _ in range(3)] == [[], [], []]


def test_an_mcp_answer_without_rows_is_a_failed_read(tmp_path):
    coolify = Coolify()
    assert len(tick(coolify, tmp_path)) == 1
    coolify.broken = {"mcp rows"}
    assert "nothing. No app is failing" not in overview(coolify)
    assert "- the last deploy of 15 apps: " in overview(coolify)
    assert tick(coolify, tmp_path) == []


def test_a_deploy_history_that_is_no_list_is_a_failed_read(tmp_path):
    coolify = Coolify(apps=8, failing=("app-02",))
    coolify.mcp_off = True
    assert len(tick(coolify, tmp_path)) == 1
    coolify.broken = {"history rows"}
    assert tick(coolify, tmp_path) == []
    assert "- the last deploy of 8 apps: GET /deployments/applications/" in overview(coolify)


@pytest.mark.parametrize("path, payload", [("/projects", ERROR), ("/projects", [200, {"message": "ok"}]),
                                           ("/projects/p1", ERROR), ("/projects/p1", [200, {"message": "ok"}])])
def test_unread_environment_names_are_said(tmp_path, path, payload):
    coolify = Coolify(failing=())
    coolify.answers[path] = payload
    text = overview(coolify)
    assert "nothing. No app is failing" not in text and "- project and environment names: GET " + path in text
    assert len(served(coolify)["resources"]) == 25


def test_a_token_that_sees_less_than_before_recovers_nothing_and_says_so(tmp_path):
    """One team-wide token, replaced by a limited one: the server and app-20 are out of its sight."""
    coolify = Coolify()
    coolify.server["is_reachable"] = False
    assert len(tick(coolify, tmp_path)) == 2
    _limited(coolify, "tok")
    assert tick(coolify, tmp_path) == []
    (line,) = tick(coolify, tmp_path)
    assert line.startswith("! Could not check 2 open problems (the token in use no longer sees them: ")
    assert "Server main is not reachable" in line and "app-20 (staging) failed its last deploy" in line
    assert tick(coolify, tmp_path) == []
    assert "NEEDS YOU: nothing. No app this token sees is failing." in overview(coolify)
    coolify.answers = {}
    assert [tick(coolify, tmp_path) for _ in range(3)] == [[], ["✓ Checked again: 2 open problems"], []]


def test_a_deleted_app_still_recovers_for_a_token_that_sees_the_whole_team(tmp_path):
    coolify = Coolify()
    assert len(tick(coolify, tmp_path)) == 1
    del coolify.apps["app-20"]
    coolify.failing = set()
    assert tick(coolify, tmp_path) == ["✓ Recovered: app-20 (staging) failed its last deploy"]


def test_a_limited_token_still_announces_the_recovery_of_an_app_it_sees(tmp_path):
    coolify = Coolify(failing=("app-01",))
    _limited(coolify, "tok")
    assert len(tick(coolify, tmp_path)) == 1
    coolify.failing = set()
    assert tick(coolify, tmp_path) == ["✓ Recovered: app-01 (staging) failed its last deploy"]


def test_a_token_that_was_always_limited_gets_no_wrong_reason_when_its_list_fails(tmp_path):
    coolify = Coolify(failing=("app-01",))
    _limited(coolify, "tok")
    assert len(tick(coolify, tmp_path)) == 1
    good = coolify.answers.pop(("/applications", "tok"))
    coolify.answers[("/applications", "tok")] = ERROR
    assert tick(coolify, tmp_path) == []
    assert tick(coolify, tmp_path) == ["! Could not check apps (GET /applications: Server Error)"]
    coolify.answers[("/applications", "tok")] = good
    assert [tick(coolify, tmp_path) for _ in range(3)] == [[], ["✓ Checked again: apps"], []]
