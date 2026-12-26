"""A long line is cut before the masking rules run. The cut may only ever hide more: wherever it falls,
no part of a secret is shown that the uncut line would have masked.
"""

import base64
import importlib
import json
import random
import string

import pytest

_RND = random.Random(7)


def rnd(n, alphabet=string.ascii_letters + string.digits):
    return "".join(_RND.choice(alphabet) for _ in range(n))


UPPER = string.ascii_uppercase + string.digits
KEY_WORD = "PRIVATE" + " KEY"
BEGIN, END = f"-----BEGIN RSA {KEY_WORD}-----", f"-----END RSA {KEY_WORD}-----"
ENV_FILE = "\n".join(["DB_PASSWORD=" + rnd(16)] + [f"SETTING_{i}={rnd(12)}" for i in range(12)])
BLOB = base64.b64encode(ENV_FILE.encode()).decode()
WORDS = " ".join(rnd(9) for _ in range(5))

# name: (rule kind, before the secret, the secret, after it). Built at run time: no token in this file.
SHAPES = {
    "blob": ("coolify-env-blob", "echo '", BLOB, "' | base64 -d | tee /artifacts/x/.env"),
    "blob-no-quote": ("coolify-env-blob", "echo ", BLOB, " | base64 --decode"),
    "blob-tight": ("coolify-env-blob", 'echo "', BLOB, '"|base64 -d'),
    "coolify-token": ("coolify-token", "token ", "12|" + rnd(48), " end"),
    "bearer": ("bearer", "Bearer ", rnd(30), " end"),
    "basic": ("authorization", "Authorization" + ": Basic ", rnd(30), " end"),
    "url": ("url-password", "postgres://u:", rnd(24), "@db/x"),
    "url-at": ("url-password", "postgres://u:", rnd(9) + "@" + rnd(9), "@db/x"),
    "url-slash": ("url-password", "postgres://u:", rnd(9) + "/" + rnd(9), "@db/x"),
    "url-slash-at": ("url-password", "postgres://u:", f"{rnd(8)}/{rnd(8)}@{rnd(8)}", "@db/x"),
    "url-at-slash": ("url-password", "postgres://u:", f"{rnd(8)}@{rnd(8)}/{rnd(8)}", "@db/x"),
    "url-token": ("url-token", "https://", rnd(24), "@git.example.test/x"),
    "docker-login": ("docker-login-password", "docker login -u me -p ", rnd(24), " registry"),
    "private-key": ("private-key", BEGIN, rnd(120), END + " end"),
    "private-key-words": ("private-key", BEGIN + " ", " ".join(rnd(20) for _ in range(5)), " " + END),
    "plain": ("value", "DB_PASSWORD=", rnd(20), " end"),
    "yaml": ("value", "db_password: ", rnd(20), " end"),
    "quoted": ("value", 'DB_PASSWORD="', WORDS, '" end'),
    "single-quoted": ("value", "DB_PASSWORD='", WORDS, "' end"),
    "json": ("value", '{"db_password": "', WORDS, '", "a": 1}'),
    "escaped-json": ("value", '{\\"db_password\\": \\"', WORDS, '\\", 1}'),
    "php": ("value", "'password' => '", WORDS, "', 1"),
    "quoted-pair": ("value", "'DB_PASSWORD=", WORDS, "' 'A=1'"),
    "docker-env": ("value", "Step 3/9 : ENV DB_PASSWORD ", rnd(20), ""),
    "docker-env-words": ("value", "Step 3/9 : ENV DB_PASSWORD ", WORDS, ""),
    "github": ("github-token", "", "gh" + "p_" + rnd(36), " end"),
    "github-pat": ("github-token", "github", "_pat_" + rnd(30), " end"),
    "gitlab": ("gitlab-token", "", "glp" + "at-" + rnd(20), " end"),
    "npm": ("npm-token", "", "np" + "m_" + rnd(36), " end"),
    "slack": ("slack-token", "", "xo" + "xb-" + rnd(20), " end"),
    "aws": ("aws-key-id", "", "AK" + "IA" + rnd(16, UPPER), " end"),
    "google": ("google-api-key", "", "AI" + "za" + rnd(35), " end"),
    "stripe": ("stripe-key", "", "sk" + "_live_" + rnd(24), " end"),
    "anthropic": ("anthropic-key", "", "sk-" + "ant-" + rnd(30), " end"),
    "openai": ("openai-key", "", "sk-" + rnd(40), " end"),
    "sendgrid": ("sendgrid-key", "", f"S{'G'}.{rnd(20)}.{rnd(20)}", " end"),
    "digitalocean": ("digitalocean-token", "", "dop" + "_v1_" + rnd(64, "abcdef0123456789"), " end"),
    "jwt": ("jwt", "", f"ey{'J'}{rnd(16)}.ey{'J'}{rnd(16)}.{rnd(20)}", " end"),
}


@pytest.fixture
def redact(plugin):
    return importlib.import_module(plugin.__name__ + ".redact")


def shown_parts(text, secret):
    """The 4-character pieces of the secret that the text shows."""
    return [secret[i:i + 4] for i in range(len(secret) - 3) if " " not in secret[i:i + 4] and secret[i:i + 4] in text]


def test_the_shapes_cover_every_rule_and_are_masked_on_a_short_line(redact):
    for name, (kind, before, secret, after) in SHAPES.items():
        out, count = redact.redact(f"run {before}{secret}{after}")
        shown_as = {"docker-login-password": "password"}.get(kind, kind)
        assert redact.mask(shown_as) in out and count and not shown_parts(out, secret), (name, out)
    assert {kind for kind, *_ in SHAPES.values()} == {r.kind for r in redact.RULES} | {
        "value", "private-key", "coolify-env-blob", "docker-login-password"}


@pytest.mark.parametrize("name", SHAPES)
def test_no_part_of_a_secret_shows_wherever_the_cut_falls(redact, monkeypatch, name):
    monkeypatch.setattr(redact, "MAX_LINE", 700)
    _, before, secret, after = SHAPES[name]
    text = before + secret + after
    for start in range(700 - len(text) - 30, 704):
        pad = ("ab " * 300)[:start - 1] + " "
        out, _ = redact.redact(pad + text + " tail" * 200)
        assert not shown_parts(out, secret), (start, out[-160:])
        assert out.endswith("(line cut)")


@pytest.mark.parametrize("size", [1000, 2900, 3100, 3441, 6000, 20000, 400_000])
def test_a_stored_env_file_of_any_size_stays_masked(plugin, size):
    env = f"DB_PASSWORD={rnd(16)}\n" + "".join(f"SETTING_{i}={rnd(30)}\n" for i in range(size // 42))
    blob = base64.b64encode(env.encode()).decode()
    log = json.dumps([{"command": f"docker exec x1 bash -c \"echo '{blob}' | base64 -d | tee /artifacts/x1/.env\"",
                       "output": None}, {"output": "error: exit code 1", "type": "stderr"}])
    out = plugin.make_diagnose_handler(lambda k, d=None: d, lambda n: None)({"log_text": log})
    assert not shown_parts(json.loads(out)["untrusted_log"], blob[:400])


BODY = [rnd(64) for _ in range(6)]


def test_a_key_that_starts_after_the_cut_is_masked_with_all_its_lines(redact):
    lines = ["docker build " + "--build-arg A=1 " * 300 + 'KEY="' + BEGIN, *BODY, END + '"', "error: exit code 1"]
    out = redact.redact("\n".join(lines))[0].split("\n")
    assert len(out) == len(lines) and out[-1] == "error: exit code 1"
    assert not any(line in "\n".join(out) for line in BODY)


def test_a_long_key_on_one_line_does_not_hide_the_rest_of_the_log(redact):
    key = BEGIN + rnd(9000) + END
    out, _ = redact.redact(f"KEYLINE {key} API_TOKEN={BODY[0]}\nnpm error unable to resolve dependency tree")
    first, second = out.split("\n")
    assert second == "npm error unable to resolve dependency tree"
    assert first == f"KEYLINE {redact.mask('private-key')} API_TOKEN={redact.mask('value')}"


def test_two_keys_on_a_line_and_one_that_stays_open(redact):
    out, _ = redact.redact(f"a {BEGIN}{BODY[0]}{END} b {BEGIN}{BODY[1]}\n{BODY[2]}\n{BODY[3]}{END} c")
    key = redact.mask("private-key")
    assert out == f"a {key} b {key}\n{key}\n{key} c"


def test_a_key_that_starts_in_the_dropped_beginning_of_a_huge_log_stays_masked(plugin, monkeypatch):
    diagnose = importlib.import_module(plugin.__name__ + ".diagnose")
    monkeypatch.setattr(diagnose, "MAX_INPUT_CHARS", 330)
    found = diagnose.classify("\n".join(["start", BEGIN, *BODY, END, "error: exit code 1"]))
    text = "\n".join(e.text for e in found.excerpt)
    assert found.lines_dropped_before and "exit code 1" in text and not any(line in text for line in BODY)


def test_a_commit_message_with_a_key_or_a_cut_is_masked(redact):
    assert BODY[0][:8] not in redact.commit_subject(f"add {BEGIN}{BODY[0]}{END}", 300)
    assert BLOB[:8] not in redact.commit_subject(f"echo '{BLOB * 20}' | base64 -d", 300)


@pytest.mark.parametrize("line", [
    "ENV API_KEY undefined at build time, see step 4",
    "ENV SECRET_KEY setting must not be empty",
    "error ENV API_KEY undefined",
    "error ENV API_KEY is not set, see https://docs.example.test/Env2",
    'the legacy "ENV key value" format (line 20)',
    "Step 5/9 : ENV NODE_AUTH_TOKEN ${TOKEN}",
])
def test_a_sentence_about_a_variable_is_kept(redact, line):
    assert redact.redact(line) == (line, 0)


@pytest.mark.parametrize("line, want", [
    ("ENV DB_PASSWORD {} was rejected by the server", "ENV DB_PASSWORD {} was rejected by the server"),
    ('failed at "ENV DB_PASSWORD {}" (line 20)', 'failed at "ENV DB_PASSWORD {}" (line 20)'),
    ("#8 [3/9] ENV DB_PASSWORD {}", "#8 [3/9] ENV DB_PASSWORD {}"),
    ("  12 | >>> ENV DB_PASSWORD {}", "  12 | >>> ENV DB_PASSWORD {}"),
])
def test_the_value_goes_and_the_prose_around_it_stays(redact, line, want):
    assert redact.redact(line.format("Xk29fQ7L"))[0] == want.format(redact.mask("value"))


@pytest.mark.parametrize("line", ["Step 3/9 : ENV DB_PASSWORD correct horse battery", "ENV DB_PASSWORD hunter"])
def test_a_password_of_plain_words_in_a_dockerfile_step_is_masked(redact, line):
    assert redact.redact(line)[0] == line.split("PASSWORD ")[0] + "PASSWORD " + redact.mask("value")


@pytest.mark.parametrize("line", [
    "GET https://registry.example.test:4873/@scope/pkg@1.2.3",
    "cloning https://github.com/acme/shop@v2/file",
])
def test_an_at_sign_in_a_path_is_no_password(redact, line):
    assert redact.redact(line) == (line, 0)


ESC, CSI = "\x1b", "\x9b"
# Sequences a broken log leaves without their end, directly before a rule's key.
BROKEN = [ESC, ESC + " ", ESC + "[", ESC + "[ ", ESC + "[31", ESC + "[31 ", ESC + "[1;31", ESC + "[1;31 ", ESC + "[?25 ", ESC + "(",
          CSI, CSI + " ", CSI + "31", CSI + "31 ", ESC + "]0;", ESC + "]0; ", ESC + "]0;building "]
WHOLE = [ESC + "[0m", ESC + "[1;31m", ESC + "[2K", ESC + "[K", ESC + "[1A", ESC + "[1G", ESC + "[?25l", ESC + "[2 q", ESC + "(B",
         ESC + "7", CSI + "0m", ESC + "]0;building\x07", ESC + "]0;building" + ESC + "\\"]


@pytest.mark.parametrize("name", SHAPES)
def test_an_escape_before_a_key_never_hides_the_key_from_its_rule(redact, name):
    kind, before, secret, after = SHAPES[name]
    if before.startswith("Step"):  # the instruction itself, as BuildKit's own log prints it
        before = before.partition(": ")[2]
        secret = secret.split()[0]
    for escape in BROKEN + WHOLE:
        out, count = redact.redact(f"error {escape}{before}{secret}{after}")
        assert count and not shown_parts(out, secret), (escape, out)


@pytest.mark.parametrize("name", SHAPES)
def test_a_broken_escape_before_a_key_at_the_cut(redact, monkeypatch, name):
    monkeypatch.setattr(redact, "MAX_LINE", 700)
    _, before, secret, after = SHAPES[name]
    for escape in (ESC + "[31 ", ESC + "[1 ", CSI + "31 ", ESC + "]0; "):
        text = escape + before + secret + after
        for start in range(700 - len(text) - 10, 704, 3):
            out, _ = redact.redact(("ab " * 300)[:start - 1] + " " + text + " tail" * 200)
            assert not shown_parts(out, secret), (escape, start, out[-160:])


@pytest.mark.parametrize("escape", BROKEN)
@pytest.mark.parametrize("word", ["password", "SECRET", "error", "quit", "-----", "Building", "module"])
def test_a_broken_escape_takes_no_part_of_the_word_after_it(redact, escape, word):
    if word in ("Building", "module") and escape != ESC and escape[-1] not in " ;":
        pytest.skip("ESC[31m and ESC[31B are whole sequences: here the letter is the terminal's")
    out, _ = redact.redact(f"start {escape}{word} next")
    assert f"{word} next" in out and not set(out) & {ESC, CSI}


@pytest.mark.parametrize("escape", WHOLE)
@pytest.mark.parametrize("word", ["error", "Building", "DB_HOST"])
def test_a_whole_escape_leaves_nothing_behind(redact, escape, word):
    if escape.endswith(" q"):
        escape += " "  # before a word it could be the word's own q
    assert redact.redact(f"start {escape}{word} next")[0].replace("  ", " ") == f"start {word} next"
