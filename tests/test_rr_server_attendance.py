"""Behaviour: whether a person is there to approve a Coolify action. Unattended runs are refused
before any Coolify request; when Hermes cannot say whether the turn is a one-shot run, the plugin
refuses too (fail closed), because Hermes' own gate approves one-shot runs by itself.
"""

import pytest


class Ctx:
    def __init__(self, surface="cli", cron=False):
        self.surface, self.cron = surface, cron

    def current_cron_execution(self):
        return object() if self.cron else None

    def session_surface(self):
        return self.surface


def _settings(key, default=None):
    return {"COOLIFYBRUECKE_URL": "https://coolify.example.test"}.get(key, default)


def _verdict(plugin, ctx):
    return plugin.action_precheck(_settings, plugin.run_context_from(ctx))


UNKNOWN = "does not say whether a person is present"


@pytest.mark.parametrize("surface", ["cli", "desktop", "tui", "telegram"])
def test_attended_when_hermes_says_the_turn_is_not_a_one_shot(plugin, session_finite, monkeypatch, surface):
    monkeypatch.delenv(plugin.HOST_PROCESS_ENV, raising=False)
    session_finite(False)
    assert _verdict(plugin, Ctx(surface)) is None


@pytest.mark.parametrize("surface", ["cli", "desktop"])
def test_a_one_shot_turn_is_refused(plugin, session_finite, surface):
    session_finite(True)
    refused = _verdict(plugin, Ctx(surface))
    assert refused and refused["error"] == "unattended"


@pytest.mark.parametrize("answer", [None, RuntimeError("moved")])
@pytest.mark.parametrize("surface", ["cli", "desktop"])
def test_when_hermes_cannot_say_the_turn_counts_as_unattended(plugin, session_finite, monkeypatch, answer, surface):
    monkeypatch.delenv(plugin.HOST_PROCESS_ENV, raising=False)
    session_finite(answer)
    refused = _verdict(plugin, Ctx(surface))
    assert refused and refused["error"] == "unattended"
    assert UNKNOWN in refused["message"] and "update the plugin" in refused["message"]


def test_the_hook_blocks_with_no_coolify_request_when_hermes_cannot_say(plugin, kit, session_finite):
    session_finite(None)
    fake = kit.FakeCoolify({})
    secrets = {"COOLIFYBRUECKE_TOKEN": "tok"}.get
    gate = plugin.make_action_gate(_settings, secrets, lambda: plugin.run_context_from(Ctx("cli")),
                                   plugin.ApprovalTickets(), transport=fake)
    decision = gate(tool_name="coolify_action", args={"kind": "restart", "target": "x"}, session_id="s1")
    assert decision["action"] == "block" and UNKNOWN in decision["message"]
    assert fake.requests == []


@pytest.mark.parametrize("env,value", [("HERMES_CRON_SESSION", "1"), ("HERMES_SINGLE_QUERY_SESSION", "1")])
def test_cron_and_single_query_env_are_unattended(plugin, monkeypatch, env, value):
    monkeypatch.setenv(env, value)
    refused = _verdict(plugin, Ctx("desktop"))
    assert refused and refused["error"] == "unattended"


@pytest.mark.parametrize("platform", ["webhook", "msgraph_webhook", "api_server"])
def test_programmatic_platforms_are_unattended(plugin, platform):
    refused = _verdict(plugin, Ctx(platform))
    assert refused and refused["error"] == "unattended"


class CtxWithOrigin(Ctx):
    """A Hermes that says what started the turn: `turn_origin()` answers, or raises, `origin`."""

    def __init__(self, origin):
        super().__init__("telegram")
        self.origin = origin

    def turn_origin(self):
        if isinstance(self.origin, BaseException):
            raise self.origin
        return self.origin


@pytest.mark.parametrize("origin", ["process_notification", "delegation_result", "kanban_wake", "a_later_one",
                                    RuntimeError("moved")])
def test_a_turn_hermes_started_itself_is_refused_before_any_request(plugin, kit, origin):
    fake = kit.FakeCoolify({})
    gate = plugin.make_action_gate(_settings, {"COOLIFYBRUECKE_TOKEN": "tok"}.get,
                                   lambda: plugin.run_context_from(CtxWithOrigin(origin)),
                                   plugin.ApprovalTickets(), transport=fake)
    decision = gate(tool_name="coolify_action", args={"kind": "restart", "target": "x"}, session_id="s1")
    assert decision["action"] == "block" and fake.requests == []
    assert "Ask the user to confirm in a message" in decision["message"]


def test_a_person_in_the_turn_makes_it_attended_again(plugin):
    ctx = CtxWithOrigin("delegation_result")
    assert _verdict(plugin, ctx)["error"] == "unattended"
    ctx.origin = None  # Hermes clears it when a person's message joins the turn
    assert _verdict(plugin, ctx) is None


@pytest.fixture
def turn():
    """Hermes' real turn event bound in this context, and its real `ctx.turn_origin()`."""
    context = pytest.importorskip("gateway.session_context")
    event = pytest.importorskip("gateway.platforms.event").MessageEvent(text="done")
    ctx = Ctx("telegram")
    ctx.turn_origin = pytest.importorskip("hermes_cli.plugin_session").turn_origin
    token = context._SESSION_TURN_EVENT.set(event)
    yield event, ctx
    context._SESSION_TURN_EVENT.reset(token)


@pytest.mark.parametrize("origin", ["process_notification", "delegation_result", "kanban_wake"])
def test_a_subagent_of_a_turn_hermes_started_is_refused_until_a_person_joins(plugin, kit, turn, origin):
    from agent.delegation_context import delegated_child_context
    event, ctx = turn
    event.set_turn_origin(origin)
    fake = kit.FakeCoolify({})
    gate = plugin.make_action_gate(_settings, {"COOLIFYBRUECKE_TOKEN": "tok"}.get, lambda: plugin.run_context_from(ctx),
                                   plugin.ApprovalTickets(), transport=fake)
    call = {"tool_name": "coolify_action", "args": {"kind": "restart", "target": "x"}, "session_id": "s1"}
    with delegated_child_context("child"):
        assert ctx.turn_origin() is None  # Hermes names no producer to a subagent
        decision = gate(**call)
        assert decision["action"] == "block" and fake.requests == []
        assert "Ask the user to confirm in a message" in decision["message"]
        event.clear_turn_origin()  # what Hermes does when a person's message joins the turn
        assert _verdict(plugin, ctx) is None
        gate(**call)
        assert fake.requests  # now the plugin plans the action with Coolify


def test_a_subagent_of_a_turn_a_person_started_stays_attended(plugin, turn):
    from agent.delegation_context import delegated_child_context
    with delegated_child_context("child"):
        assert _verdict(plugin, turn[1]) is None


@pytest.mark.parametrize("attribute, refused", [("missing", False), ("raises", True)])
def test_a_changed_private_origin_read(plugin, turn, monkeypatch, attribute, refused):
    """Gone: the public answer alone decides. There but failing: nobody is taken to be present."""
    import gateway.session_context as context

    def fails():
        raise RuntimeError("changed")

    turn[1].turn_origin = lambda: None
    if attribute == "missing":
        monkeypatch.delattr(context, "bound_turn_origin")
    else:
        monkeypatch.setattr(context, "bound_turn_origin", fails)
    assert bool(_verdict(plugin, turn[1])) is refused


def test_a_cron_execution_from_ctx_is_unattended(plugin):
    refused = _verdict(plugin, Ctx("desktop", cron=True))
    assert refused and refused["error"] == "unattended"
