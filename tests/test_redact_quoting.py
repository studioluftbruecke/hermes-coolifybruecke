"""Quotes and colour codes around a secret never decide whether it is masked. A build log shows shell
commands inside shell commands, JSON inside JSON and terminal codes anywhere, so every rule's shape is
tried in every dress.
"""

import base64
import importlib
import json
import pathlib
import shlex
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from test_redact_cut import SHAPES, shown_parts  # noqa: E402

# The env file step of `app/Jobs/ApplicationDeploymentJob.php`, and what `executeInDocker()` of
# `bootstrap/helpers/docker.php` makes of each quote in it, in Coolify's public source at these releases.
STEP = "echo '$envs_base64' | base64 -d | tee $path > /dev/null"
COOLIFY = {
    "v4.0.0-beta.420": (STEP, "'"),
    "v4.0.0-beta.467": (STEP, r"'\''"),
    "v4.0.0": (STEP, r"'\''"),
    "v4.3.24": (STEP, r"'\''"),
}
UUID = "x8kws0ck4ggkc48wgo8s4w0k"
PATHS = [f"/artifacts/{UUID}/.env", "/artifacts/build-time.env", f"/data/coolify/applications/{UUID}/.env"]
PASSWORD = "Tr0ub" + "4dorAnd3HorseStaple"


def env_blob(size):
    text = f"APP_ENV=production\nDB_PASSWORD={PASSWORD}\n"[-size if size < 40 else 0:]
    text += "".join(f"SETTING_{i}=some value\n" for i in range(size // 21))
    return base64.b64encode(text.encode()).decode()


def diagnosed(plugin, log):
    """The log lines `coolify_diagnose` hands the model, without the random marker around them."""
    answer = json.loads(plugin.make_diagnose_handler(lambda k, d=None: d, lambda n: None)({"log_text": log}))
    return "\n".join(answer["untrusted_log"].split("\n")[1:-1])


def coolify_command(release, blob, path=PATHS[0]):
    step, quote = COOLIFY[release]
    command = step.replace("$envs_base64", blob).replace("$path", path)
    return f"docker exec {UUID} bash -c '" + command.replace("'", quote) + "'"


@pytest.fixture
def redact(plugin):
    return importlib.import_module(plugin.__name__ + ".redact")


@pytest.mark.parametrize("size", [12, 60, 300, 3500, 9000, 60_000])
@pytest.mark.parametrize("release", COOLIFY)
def test_the_env_file_coolify_writes_is_masked_in_every_log_format(plugin, redact, release, size):
    blob = env_blob(size)
    for path in PATHS:
        command = coolify_command(release, blob, path)
        entries = json.dumps([{"command": command, "output": None, "hidden": True},
                              {"command": None, "output": "error: exit code 1", "type": "stderr"}])
        for log in (command, "2025-Dec-25 10:11:12.123456 " + command, entries, entries.replace("/", "\\/"),
                    entries.replace("'", "\\u0027"), json.dumps(entries), "x" + entries):
            assert not shown_parts(redact.redact(log)[0], blob), log[:200]
            assert not shown_parts(diagnosed(plugin, log), blob), log[:200]


def in_single(text):
    return "docker exec x bash -c '" + text.replace("'", r"'\''") + "'"


def in_double(text):
    return 'docker exec x bash -c "' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def hex_json(text):
    """As PHP writes JSON with its JSON_HEX flags."""
    return json.dumps({"command": text}).replace("'", "\\u0027").replace('\\"', "\\u0022").replace("<", "\\u003C")


DRESSES = {
    "plain": lambda t: t,
    "bash single": in_single,
    "bash double": in_double,
    "shlex": lambda t: "bash -c " + shlex.quote(t),
    "single in single": lambda t: in_single(in_single(t)),
    "double in single": lambda t: in_single(in_double(t)),
    "single in double": lambda t: in_double(in_single(t)),
    "json": lambda t: json.dumps({"command": t}),
    "json after a newline": lambda t: json.dumps({"output": "start\n" + t + "\nend"}),
    "bash in json": lambda t: json.dumps({"command": in_single(t)}),
    "json in json": lambda t: json.dumps({"log": json.dumps({"command": t})}),
    "bash in json in json": lambda t: json.dumps({"log": json.dumps({"command": in_single(t)})}),
    "php json": lambda t: json.dumps({"command": in_single(t)}).replace("/", "\\/"),
    "hex json": hex_json,
    "bash in hex json": lambda t: hex_json(in_single(t)),
}


@pytest.mark.parametrize("command", [
    "echo {} | base64 -d > /a/.env", 'echo "{}" | base64 -d', "echo -n '{}' | base64 --decode",
    "printf '%s' '{}' | base64 -di", 'printf "{}" | base64 -id', r"printf '{}\n' | base64 -D",
    "base64 -d <<< '{}' > .env", 'base64 --decode <<<"{}"', "echo '{}'|base64 -d",
    "echo  '{}'   |   base64   -d", "echo '{}' | base64 --ignore-garbage -d", "echo '{}' | tr -d ' ' | base64 -d",
    "X='{}'; echo $X | base64 -d", "echo '{}' | sudo base64 -d | tee .env",
])
def test_a_decoded_blob_is_masked_whatever_command_and_quotes_carry_it(redact, command):
    blob = env_blob(300)
    for name, dress in DRESSES.items():
        assert not shown_parts(redact.redact(dress(command.format(blob)))[0], blob), name


def test_a_line_that_decodes_keeps_what_is_no_blob(redact):
    out, _ = redact.redact(coolify_command("v4.3.24", env_blob(300), PATHS[2]))
    assert out.startswith(f"docker exec {UUID} bash -c 'echo ")
    assert out.endswith(f"| base64 -d | tee {PATHS[2]} > /dev/null'")
    line = "cat deploy/secretfile | base64 -d; git checkout " + "0a1b2c3d" * 5
    assert redact.redact(line) == (line, 0)


WORDS = "aX7 kQ2m9 Zr4tV w8Lp3 yB6n"
COMMANDS = {
    "build-arg": ("docker build --build-arg DB_PASSWORD='", "' ."),
    "build-arg pair": ("docker build --build-arg 'DB_PASSWORD=", "' ."),
    "build-arg pair double": ('docker build --build-arg "DB_PASSWORD=', '" .'),
    "env flag": ('docker run -e API_TOKEN="', '" shop'),
    "env flag pair": ("docker run -e 'API_TOKEN=", "' shop"),
    "export": ("export SECRET_KEY='", "' && npm run build"),
    "export double": ('export SECRET_KEY="', '" && npm run build'),
    "ENV words": ("Step 3/9 : ENV DB_PASSWORD '", "'"),
    "ENV equals": ('ENV DB_PASSWORD="', '"'),
    "json body": ("curl -d '{\"password\": \"", "\"}' https://x.example.test"),
    "docker login": ("docker login -u me -p '", "' registry"),
    "docker login double": ('docker login -u me --password="', '" registry'),
}


@pytest.mark.parametrize("dress", DRESSES)
@pytest.mark.parametrize("name", COMMANDS)
def test_a_quoted_value_with_spaces_in_a_command_is_masked_in_every_dress(redact, name, dress):
    before, after = COMMANDS[name]
    line = DRESSES[dress](before + WORDS + after)
    assert not shown_parts(redact.redact(line)[0], WORDS), line


@pytest.mark.parametrize("dress", DRESSES)
def test_a_shell_value_that_holds_a_single_quote_is_masked_to_its_end(redact, dress):
    line = DRESSES[dress](r"export DB_PASSWORD='aX7 kQ2m9'\''Zr4tV w8Lp3 yB6n' && npm run build")
    assert not shown_parts(redact.redact(line)[0], "aX7 kQ2m9 Zr4tV w8Lp3 yB6n"), line


@pytest.mark.parametrize("dress", DRESSES)
@pytest.mark.parametrize("name", SHAPES)
def test_every_shape_is_masked_in_every_dress(redact, name, dress):
    _, before, secret, after = SHAPES[name]
    line = DRESSES[dress](before + secret + after)
    assert not shown_parts(redact.redact(line)[0], secret), line


@pytest.mark.parametrize("header", ['"Authorization": "Basic {}"', "'Authorization' => 'Basic {}'",
                                    '-H "Authorization: Basic {}"'])
def test_a_header_in_json_or_php_is_masked(redact, header):
    secret = SHAPES["basic"][2]
    for name, dress in DRESSES.items():
        assert not shown_parts(redact.redact(dress(header.format(secret)))[0], secret), name


ESC, CSI = "\x1b", "\x9b"
CODES = {
    "colour": ESC + "[31m", "colours": ESC + "[1;38;5;12m", "colons": ESC + "[38:5:1m", "reset": ESC + "[0m",
    "short reset": ESC + "[m", "clear": ESC + "[2K", "up": ESC + "[1A", "line up": ESC + "[1F",
    "column": ESC + "[1G", "position": ESC + "[2;5H", "scroll": ESC + "[2S", "delete": ESC + "[1P",
    "insert": ESC + "[1@", "report": ESC + "[6n", "attributes": ESC + "[0c", "cursor": ESC + "[?25h",
    "paste mode": ESC + "[?2004l", "keys": ESC + "[>4;1m", "cursor style": ESC + "[2 q", "soft reset": ESC + "[!p",
    "charset": ESC + "(B", "save": ESC + "7", "full reset": ESC + "c", "index": ESC + "M",
    "title": ESC + "]0;t\x07", "title st": ESC + "]0;t" + ESC + "\\", "link": ESC + "]8;;http://x\x07",
    "device string": ESC + "P1$r0m" + ESC + "\\", "c1 colour": CSI + "31m", "c1 scroll": CSI + "2S",
    "lone": ESC, "lone space": ESC + " ", "open": ESC + "[", "open space": ESC + "[ ", "broken": ESC + "[31",
    "broken space": ESC + "[31 ", "broken semicolon": ESC + "[1;", "broken private": ESC + "[?25",
    "broken charset": ESC + "(", "broken title": ESC + "]0;", "c1": CSI, "c1 broken": CSI + "31",
    "twice": ESC + "[" + ESC + "[", "broken then reset": ESC + "[3" + ESC + "[0m", "return": "\r", "bell": "\x07",
}


def positions(before, secret, after):
    """The code at every character of what a rule looks for, and at the start, middle and end of the secret."""
    for i in range(len(before) + 1):
        yield i, before[:i], before[i:] + secret + after
    for i in (1, len(secret) // 2, len(secret) - 1, len(secret)):
        yield len(before) + i, before + secret[:i], secret[i:] + after


@pytest.mark.parametrize("code", CODES)
def test_a_code_anywhere_in_a_shape_never_shows_the_secret(redact, code):
    shown = []
    for name, (_, before, secret, after) in SHAPES.items():
        for at, left, right in positions(before, secret, after):
            if code == "return" and 0 < at <= len(before + secret):
                continue  # what follows is written over what came before: no name or value is in one piece
            out, _ = redact.redact("error " + left + CODES[code] + right)
            if shown_parts(out, secret):
                shown.append((name, at, out[:120]))
    assert not shown, (len(shown), shown[:5])


@pytest.mark.parametrize("code", ["colour", "report", "scroll", "broken", "broken semicolon", "open", "title", "c1 broken"])
def test_a_code_in_a_shape_at_the_cut(redact, monkeypatch, code):
    monkeypatch.setattr(redact, "MAX_LINE", 700)
    for name, (_, before, secret, after) in SHAPES.items():
        for left, right in ((before, secret + after), (before[:-1], before[-1:] + secret + after),
                            (before + secret[:7], secret[7:] + after), ("", before + secret + after)):
            text = left + CODES[code] + right
            for start in range(700 - len(text) - 10, 704, 9):
                out, _ = redact.redact(("ab " * 300)[:start - 1] + " " + text + " tail" * 200)
                assert not shown_parts(out, secret), (name, start, out[-160:])


@pytest.mark.parametrize("line", [
    r"docker exec x bash -c 'npm run build && echo '\''done'\'''", r'{"command": "echo \"done\"", "path": "a\/b"}',
    r"sh -c 'echo \u0027ok\u0027'", r"C:\new\token_store\readme.txt",
])
def test_a_quoted_line_without_a_secret_stays_as_it_is(redact, line):
    assert redact.redact(line) == (line, 0)


@pytest.mark.parametrize("tail, wanted", [("exit code: 137", "build_oom"), ("no space left on device", "disk_or_build_cache"),
                                          ("exit code: 137 " + "x " * 6000, "build_oom")])
def test_a_cause_after_the_cut_of_its_line_is_still_found(plugin, tail, wanted):
    diagnose = importlib.import_module(plugin.__name__ + ".diagnose")
    log = "start\nerror: docker build " + "--build-arg A=1 " * 400 + f"--build-arg DB_PASSWORD={PASSWORD} . {tail}\nend"
    short = diagnose.classify("start\nerror: docker build . " + tail[:30] + "\nend")
    found = diagnose.classify(log)
    assert (found.class_id, found.confidence) == (short.class_id, short.confidence) and short.class_id == wanted
    assert PASSWORD[:6] not in json.dumps(diagnose.render_for_model(found))


TAIL = "Zq8wVn3Lm5RtAAk2Yd7H"  # twenty characters after the quote


@pytest.mark.parametrize("quote", ['"', "'"], ids=["double", "single"])
@pytest.mark.parametrize("line", ["docker login -u bot -p ab{q}{t} registry.example.org", "docker login --password ab{q}{t} registry.example.org",
                                  "docker login --password=ab{q}{t} -u bot", "RUN x --client_secret=ab{q}{t} --next 1", "API_KEY=ab{q}{t} make"])
def test_a_quote_inside_an_unquoted_secret_does_not_end_it(redact, line, quote):
    out = redact.redact(line.format(q=quote, t=TAIL))[0]
    assert not any(TAIL[i:i + 4] in out for i in range(len(TAIL) - 3)), out


@pytest.mark.parametrize("line,kept", [('{"cmd":"TOKEN=ab12cd34","image":"node:20"}', "node:20"), ("docker login -u bot -p 'x1y2z3' registry.example.org", "registry.example.org"),
                                       ("sh -c 'API_KEY=ab12cd34' && npm run build", "npm run build")])
def test_what_stands_after_a_closed_secret_stays_readable(redact, line, kept):
    out = redact.redact(line)[0]
    assert kept in out


def test_a_printed_blob_that_starts_with_a_slash_is_masked_and_a_path_is_not(redact):
    blob = base64.b64encode(b"\xff\xef" + b"DB_PASSWORD=" + TAIL.encode() + b"\n" * 3).decode()
    assert blob.startswith("/")
    for q in ("'", '"'):
        out = redact.redact(f"echo {q}{blob}{q} | base64 -d | tee /artifacts/build/x1/.env")[0]
        assert blob[4:24] not in out and "/artifacts/build/x1/.env" in out
