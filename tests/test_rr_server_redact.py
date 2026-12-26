"""Behaviour: text from outside (a pasted build log, a notebook entry) reaches the model with the
common app secrets masked: the plugin's own rules first, then Hermes' redactor as a second pass.
"""

import importlib
import json
import time

import pytest

R = "Xk29fQ7LmP3vT8wZ1bN6"  # filler for synthetic secrets, built at run time


def test_common_app_secrets_in_a_pasted_log_are_masked(plugin):
    diag = importlib.import_module(plugin.__name__ + ".diagnose")
    secrets = {
        "Laravel APP_KEY": (f"RUN echo APP_KEY=base64:{R}{R}= >> .env", f"base64:{R}{R}"),
        "RAILS_MASTER_KEY": (f"--build-arg RAILS_MASTER_KEY={R}{R}", f"{R}{R}"),
        "JWT_KEY": (f"JWT_KEY={R}11", f"{R}11"),
        "LICENSE_KEY": (f"LICENSE_KEY={R}12", f"{R}12"),
    }
    log = "\n".join(["#1 [internal] load build definition"] + [line for line, _ in secrets.values()]
                    + ["error: exit code 1"])
    text = json.dumps(diag.render_for_model(diag.classify(log, source="pasted")))
    leaked = [name for name, (_, secret) in secrets.items() if secret in text]
    assert leaked == []


def test_a_notebook_entry_masks_an_app_key(plugin, tmp_path):
    notes = importlib.import_module(plugin.__name__ + ".notes")
    book = notes.Notebook(tmp_path)
    book.append(f"the shop needs APP_KEY=base64:{R}{R}= after a restore", author="agent")
    assert f"{R}{R}" not in book.read(10_000)["text"]


def test_hermes_redactor_runs_as_a_second_pass(plugin, monkeypatch):
    import sys
    import types

    redact = importlib.import_module(plugin.__name__ + ".redact")
    fake = types.ModuleType("agent.redact")
    setattr(fake, "redact_sensitive_text", lambda text, force=False: text.replace("CANARY-" + R, "***"))
    if "agent" not in sys.modules:
        monkeypatch.setitem(sys.modules, "agent", types.ModuleType("agent"))
    monkeypatch.setitem(sys.modules, "agent.redact", fake)
    text, count = redact.redact(f"line one\nshape only Hermes knows: CANARY-{R}\nline three")
    assert f"CANARY-{R}" not in text and count == 1
    assert text.count("\n") == 2, "line numbers still point at the original log"


ESC = "\x1b"
PW = "Tr0ub" + R[:8]
COOLIFY_TOKEN = "12|" + (R * 2)
GITHUB_TOKEN = "gh" + "p_" + (R * 2)[:36]


def _shown(plugin, line):
    """What `coolify_diagnose` hands the model for a pasted log with this line."""
    return plugin.make_diagnose_handler(lambda k, d=None: d, lambda n: None)({"log_text": "start\n" + line})


@pytest.mark.parametrize("line, secret", [
    (f"error {ESC}[36mDB_PASSWORD{ESC}[0m={PW}", PW),
    (f"error {ESC}[36mDB_PASSWORD:{ESC}[0m {PW}", PW),
    (f"error {ESC}[33m{COOLIFY_TOKEN}{ESC}[0m", COOLIFY_TOKEN),
    (f"error {ESC}(B{ESC}[m{GITHUB_TOKEN}", GITHUB_TOKEN),
    (f"error {ESC}]0;building\x07{GITHUB_TOKEN}", GITHUB_TOKEN),
    (f"error progress 10%\r{GITHUB_TOKEN}", GITHUB_TOKEN),
    (f'error DB_PASSWORD="abc {PW}"', PW),
    (f"error DB_PASSWORD='abc {PW}' next", PW),
    (f'error DB_PASSWORD="abc {PW}', PW),
    (f'error {{"db_password": "abc {PW}"}}', PW),
    (f'error {{"msg": "connect with DB_PASSWORD={PW}"}}', PW),
    (f"error 'DB_PASSWORD=abc {PW}' 'APP=demo'", PW),
    (f"error createuser --password={PW}", PW),
    (f"error postgres://u:x@{PW}@db/x", PW),
    (f"error postgres://u:x/{PW}@db/x", PW),
    (f"error redis://:{PW}@cache:6379", PW),
    (f"error ENV DB_PASSWORD {PW}", PW),
    (f"error ENV DB_PASSWORD abc {PW}", PW),
    (f"error 'password' => '{PW}'", PW),
    (f"error echo '{'QUJD' * 20}{PW}' | base64 --decode", PW),
], ids=["ansi-key", "ansi-yaml", "ansi-token", "charset-token", "title-token", "progress-token", "quoted", "single-quoted",
        "unclosed", "json", "inside-a-message", "quoted-pair", "flag", "url-at", "url-slash", "url-no-user", "docker-env", "docker-env-words", "php", "blob-decode"])
def test_a_secret_in_a_known_format_is_masked_however_the_log_dresses_it(plugin, line, secret):
    out = _shown(plugin, line)
    assert secret not in out and "[REDACTED:" in out


@pytest.mark.parametrize("line", [
    "error npm http fetch GET 200 https://registry.example.test:4873/@scope/pkg",
    "error image registry.example.test:5000/shop@sha256:4f2a9c1e not found",
    "error ENV NODE_ENV production",
    "error ENV DB_PASSWORD $DB_PASSWORD",
    "error DATABASE_URL is not set",
    'error say "hello there" KEY',
])
def test_a_harmless_line_reaches_the_model_unchanged(plugin, line):
    assert line in json.loads(_shown(plugin, line))["untrusted_log"]


def test_text_after_a_masked_quoted_value_stays(plugin):
    assert "failed at step 3" in _shown(plugin, f'error DB_PASSWORD="abc {PW}" failed at step 3')


def test_a_commit_message_with_colour_codes_is_masked(plugin):
    redact = importlib.import_module(plugin.__name__ + ".redact")
    assert GITHUB_TOKEN not in redact.commit_subject(f"use {ESC}[33m{GITHUB_TOKEN}{ESC}[0m", 300)


LONG = 2_000_000
SHAPES = {
    "a-": "a-", "a.": "a.", "a1.b2:": "a1.b2:", "scheme": "http://a:", "scheme-at": "x://a:b?", "docker login ": "docker login ",
    "quotes": 'a="', "ENV": "ENV A ", "key-": "key=key ", "letters": "x", "escapes": ESC + "[1", "titles": ESC + "]0;", "pipes": "echo 'QUJD",
}


@pytest.mark.parametrize("unit", SHAPES.values(), ids=SHAPES)
def test_one_very_long_line_does_not_freeze_hermes(plugin, unit):
    """The masking rules hold the interpreter lock, so their time is every session's time."""
    line = "error " + (unit * (LONG // len(unit) + 1))[:LONG]
    started = time.process_time()
    _shown(plugin, line)
    redact = importlib.import_module(plugin.__name__ + ".redact")
    redact.commit_subject(line)
    assert time.process_time() - started < 3.0

