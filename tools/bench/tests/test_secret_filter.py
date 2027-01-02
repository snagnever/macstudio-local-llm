"""The check of the texts that leave the rig. Every key here is invented, and made when the test runs: the secret scan reads this file."""
import json
import time

import pytest

import secret_filter

ADDRESSES = secret_filter.addresses  # the real one: the tests of the values replace it
MIX, HEX = "a1B2c3D4e5F6g7H8" * 8, "0123456789abcdef" * 4
PEM = "-----BEGIN OPENSSH " + "PRIVATE KEY-----\n" + f"{MIX[:64]}\n" * 3 + "-----END OPENSSH " + "PRIVATE KEY-----"
KEYS = {
    "anthropic": "sk-" + "ant-api03-" + MIX[:93] + "AA", "openai": "sk-" + "proj-" + MIX[:74] + "T3Blbk" + "FJ" + MIX[:74],
    "rig service": "sk-" + HEX, "github": "ghp" + "_" + MIX[:36], "github fine": "github" + "_pat_" + MIX[:22] + "_" + MIX[:59],
    "gitlab": "glpat" + "-" + MIX[:20], "hugging face": "hf" + "_" + "aBcDeFgHiJ" * 3 + "aBcD", "aws": "AKIA" + "ABCDEFGH23456723",
    "google": "AIza" + MIX[:35], "slack": "xoxb" + "-123456789012-123456789012-" + MIX[:24], "npm": "npm" + "_" + MIX[:36],
    "stripe": "sk_" + "live_" + MIX[:24], "tailscale": "tskey" + "-auth-" + MIX[:12] + "CNTRL-" + MIX[:32], "groq": "gsk" + "_" + MIX[:52],
    "jwt": "eyJ" + "hbGciOiJIUzI1NiJ9" + ".eyJ" + "zdWIiOiIxMjM0NTY3ODkwIn0" + "." + MIX[:43], "private key": PEM,
}


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(secret_filter, "LOOK_S", 0)
    monkeypatch.setattr(secret_filter, "addresses", lambda: set())
    return tmp_path


def key_file(home, name, text):
    path = home / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


@pytest.mark.parametrize("name", KEYS)
def test_a_key_is_found_and_hidden(name):
    text = f"The server answered 401 with {KEYS[name]}, so it starts again."
    assert secret_filter.find(text)
    assert secret_filter.hide(text) == "The server answered 401 with [hidden], so it starts again."


@pytest.mark.parametrize("name", KEYS)
def test_a_key_in_json_is_hidden_and_the_json_stays_good(name):
    """A new line is \\n there, so the letter n is before the key."""
    data = {"a": f"first\n{KEYS[name]}\n\"quoted\" \\ last", "b": [1.5, None, f"é{KEYS[name]}"]}
    found = json.loads(secret_filter.hide_json(data))
    assert found["a"].startswith("first\n[hidden]") and found["a"].endswith("\"quoted\" \\ last")
    assert found["b"][:2] == [1.5, None] and found["b"][2] == "é[hidden]"


def test_a_header_with_a_token_is_hidden():
    assert secret_filter.hide(f"curl -H 'Authorization: Bearer {MIX[:30]}' x") == "curl -H 'Authorization: [hidden]' x"


def test_a_key_that_was_cut_is_hidden():
    assert secret_filter.hide(f"It failed with {KEYS['anthropic'][:40]}…") == "It failed with [hidden]…"


@pytest.mark.parametrize("text", [
    "", "The model does not fit in memory with a context of 128k.", "qwen3.6-35b-a3b-mtp against nemochonk-concise-v2-oq4e",
    "task-scheduler-with-priority-queue-2 and disk-usage-of-the-whole-machine-1", "hf_hub_download(repo_id=name)", "npm_config_registry_of_the_user",
    "sk-learn is scikit-learn", "class sk-loading-spinner-container", "a Bearer token is necessary", "-----BEGIN CERTIFICATE-----",
    f"sha256 {HEX}", "AKIA is the start of a key"])
def test_a_usual_text_does_not_change(text):
    assert secret_filter.find(text) is None and secret_filter.hide(text) == text


def test_a_long_hexadecimal_value_is_found_only_in_the_strict_check():
    """The password of the router panel has 24 characters, and no rule can tell it from a hash."""
    assert secret_filter.find(f"The password is {HEX[:24]}.", strict=True)
    assert secret_filter.find("The commit is 41ad7cf8, with 123456789012345678901234 tokens.", strict=True) is None


@pytest.mark.parametrize("name", [".config/rig-live/keys", ".config/rig-panel/panel.key", ".config/llm-router/client.key"])
def test_the_keys_of_this_mac_are_found_by_their_value(home, name):
    key = HEX[:48]
    assert secret_filter.find(f"?key={key}") is None
    key_file(home, name, f"# <key> <name>\n{key} a-person-with-a-long-name\n")
    assert secret_filter.find(f"?key={key}")
    assert secret_filter.hide(f"x{key}y a-person-with-a-long-name") == "x[hidden]y a-person-with-a-long-name"


def test_a_key_file_that_changes_is_read_again(home):
    path = key_file(home, ".config/rig-live/keys", f"{HEX[:48]} ana\n")
    assert secret_filter.find(HEX[:48])
    path.write_text(f"{HEX[1:49]} ana\n{HEX[2:50]} bia\n")
    assert secret_filter.hide(f"{HEX[2:50]} {HEX[:30]}") == f"[hidden] {HEX[:30]}"
    path.unlink()
    assert secret_filter.find(HEX[2:50]) is None


def test_a_short_value_or_a_file_that_is_not_readable_hides_nothing(home):
    key_file(home, ".config/rig-panel/panel.key", "sk-test\n")
    (home / ".config/rig-live/keys").mkdir(parents=True)
    assert secret_filter.hide("sk-test") == "sk-test"


def streamed(text, size):
    stream = secret_filter.Stream()
    parts = [stream.add(text[i:i + size]) for i in range(0, len(text), size)]
    return parts + [stream.end()]


@pytest.mark.parametrize("size", [1, 7, 100, 5000])
@pytest.mark.parametrize("name", KEYS)
def test_a_key_that_comes_in_parts_is_hidden(name, size):
    for before, after in (("Use ", " now."), ("Use\n", ""), ("x=", "\n\nThe end.")):
        assert "".join(streamed(before + KEYS[name] + after, size)) == f"{before}[hidden]{after}"


@pytest.mark.parametrize("size", [1, 9])
def test_a_token_after_its_word_is_hidden_in_parts(size):
    assert "".join(streamed(f"Authorization: Bearer {MIX[:30]} x", size)) == "Authorization: [hidden] x"


@pytest.mark.parametrize("size", [1, 9])
def test_a_key_of_this_mac_that_comes_in_parts_is_hidden(home, size):
    key_file(home, ".config/rig-live/keys", f"{HEX[:48]} ana\n")
    assert "".join(streamed(f"?key={HEX[:48]} x", size)) == "?key=[hidden] x"


@pytest.mark.parametrize("text", ["A usual text, with words.\n\n- and `code()`", "思考" * 600, MIX * 20, "a" * 3000, "-----" * 300,
                                  "-----BEGIN CERTIFICATE-----\nabc", "a Bearer "])
def test_a_stream_gives_all_of_a_usual_text(text):
    assert "".join(streamed(text, 11)) == text


def test_a_stream_waits_only_for_the_start_of_a_key():
    stream = secret_filter.Stream()
    assert [stream.add("The mod"), stream.add("el asks for disk-"), stream.add(" and s"), stream.add("k"), stream.add("-l"), stream.add("earn. "), stream.end()] == [
        "The mod", "el asks for disk-", " and ", "", "", "sk-learn. ", ""]
    assert [stream.add("g"), stream.end(), stream.end()] == ["", "g", ""]


def test_a_private_key_with_its_new_lines_as_an_escape_is_hidden_in_parts():
    """The model can write a key inside a string of a program."""
    text = "key = '" + PEM.replace("\n", "\\n") + "' # end"
    for size in range(1, 20):
        assert "".join(streamed(text, size)) == "key = '[hidden]' # end"


@pytest.mark.parametrize("level", [0, 1, 2, 3])
def test_a_private_key_in_json_in_json_is_hidden(level):
    """The result of a tool is often JSON text inside a text. Each level of JSON adds backslashes before the n."""
    text = PEM
    for _ in range(level):
        text = json.dumps({"key": text, "next": "a\\b"})
    out = secret_filter.hide_json([text, "It stays."])
    assert json.loads(out)[1] == "It stays." and out == json.dumps([text.replace(text[text.index("-----BEGIN"):text.rindex("-----") + 5], "[hidden]"), "It stays."])
    for size in (1, 7):
        assert "".join(streamed(text, size)) == json.loads(out)[0]


@pytest.mark.parametrize("kind, headers", [
    ("RSA PRIVATE KEY", "Proc-Type: 4,ENCRYPTED\nDEK-Info: AES-128-CBC,0A1B2C3D4E5F60718293A4B5C6D7E8F9"),
    ("PGP PRIVATE KEY BLOCK", "Version: GnuPG v2\nComment: The key of José, https://example.com"),
    ("PGP PRIVATE KEY BLOCK", 'Comment: a "quoted" word\nComment: C:\\keys\\temp\\')])
@pytest.mark.parametrize("level", [0, 1, 2])
def test_a_private_key_with_headers_is_hidden(kind, headers, level):
    """A key with a password and a PGP key have lines before the base64."""
    dashes, body = "-" * 5, "\n".join(["a1B2c3D4" * 8] * 3)
    text = f"Look: {dashes}BEGIN {kind}{dashes}\n{headers}\n\n{body}\n{dashes}END {kind}{dashes} and go on: yes."
    for _ in range(level):
        text = json.dumps(text)
    clean = json.loads(secret_filter.hide_json(text))
    for size in (1, 2, 7, 50):
        assert "".join(streamed(text, size)) == clean
    for _ in range(level):
        clean = json.loads(clean)
    assert clean == "Look: [hidden] and go on: yes."


def test_a_key_in_a_long_word_is_hidden():
    path = "a/" * 600
    assert "".join(streamed(f"{path}{KEYS['github']}/{path}", 13)) == f"{path}[hidden]/{path}"


def test_a_stream_is_fast(monkeypatch):
    """A page that opens late reads each row of the live text from its start: 100,000 rows in a long test."""
    monkeypatch.setattr(secret_filter, "LOOK_S", 1)
    stream, words = secret_filter.Stream(), "The model writes a task-list, and then it uses the disk as a cache. "
    start = time.process_time()
    for _ in range(20_000):
        stream.add(words)
    assert time.process_time() - start < 1.5  # 0.2 s on the MacBook


# The private data that is no key

PRIVATE = {"the tailnet": "rig.tail0a1b2c.ts.net", "an address of the tailnet": "100.101.102.103", "an address of the local network": "192.168.0.12",
           "another one": "10.0.0.7", "the third block": "172.20.1.2", "IPv6": "fd7a:115c:a1e0::1234", "an e-mail": "ana.b+x@example.com",
           "a home folder": "/Users/ana/work/a.log", "a home folder of Linux": "/home/ana"}


@pytest.mark.parametrize("name", PRIVATE)
def test_a_note_cannot_have_private_data(name):
    """Only the strict check uses the form: a question of a test can have an invented address."""
    text = f"It reads {PRIVATE[name]}, and stops."
    assert secret_filter.find(text, strict=True) and PRIVATE[name] not in secret_filter.find(text, strict=True)
    assert secret_filter.hide(text, strict=True) == "It reads [hidden], and stops."
    assert secret_filter.find(text) is None and secret_filter.hide(text) == text


@pytest.mark.parametrize("text", [
    "Splash 1.9.3 answers on 127.0.0.1, port 8585.", "The limit is 100.5 GB and 10.25 s.", "Version 8.8.8.8 or 172.32.0.1 or 100.128.0.1 or 192.168.0.999",
    "qwen@4bit is faster", "It is in /Users/Shared and in ~/rig-drivers", "the users/home pages", "tokens.ts.network", "A ratio of 0.97 (0.95 to 0.99)."])
def test_a_usual_note_has_no_private_data(text):
    assert secret_filter.find(text, strict=True) is None and secret_filter.hide(text, strict=True) == text


def private_home(home, monkeypatch):
    key_file(home, ".config/rig-live/hosts", "# names of this Mac\nrig.tail0a1b2c.ts.net\nmac-studio\n")
    key_file(home, ".gitconfig", "[user]\n\tname = Ana\n\temail = ana@example.com\n")
    monkeypatch.setattr(secret_filter, "addresses", lambda: {"100.101.102.103", "192.168.0.1"})


def test_the_private_data_of_this_mac_is_hidden_by_its_value(home, monkeypatch):
    text = f"rig.tail0a1b2c.ts.net 100.101.102.103 192.168.0.1 ana@example.com {home}/a.log"
    assert secret_filter.hide(text) == text.replace(str(home), "[hidden]")
    private_home(home, monkeypatch)
    assert secret_filter.hide(text) == "rig.[hidden] [hidden] [hidden] [hidden] [hidden]/a.log"
    assert json.loads(secret_filter.hide_json([f"\n{text}"])) == ["\nrig.[hidden] [hidden] [hidden] [hidden] [hidden]/a.log"]


def test_a_longer_value_is_another_one(home, monkeypatch):
    private_home(home, monkeypatch)
    text = f"192.168.0.12 1192.168.0.1 192.168.0.1.5 diana@example.com ana@example.community {home}x mac-studio 100.101.102.10"
    assert secret_filter.hide(text) == text


@pytest.mark.parametrize("size", [1, 5])
def test_the_private_data_of_this_mac_is_hidden_in_parts(home, monkeypatch, size):
    private_home(home, monkeypatch)
    text = f"It is {home}/a.log on 192.168.0.1, 192.168.0.12 and ana@example.com"
    assert "".join(streamed(text, size)) == "It is [hidden]/a.log on [hidden], 192.168.0.12 and [hidden]"


def test_the_addresses_of_this_mac_need_no_request():
    assert all(secret_filter.re.fullmatch(r"[0-9]+(?:[.][0-9]+){3}", address) for address in ADDRESSES()) and "127.0.0.1" not in ADDRESSES()


def test_a_mac_with_no_network_has_no_address(monkeypatch):
    def refuse(*_):
        raise OSError("no network")
    monkeypatch.setattr(secret_filter.socket, "socket", refuse)
    assert ADDRESSES() == set()


def test_json_keeps_its_form():
    """A key that starts in one text does not hide the next one. Also the names in an object are checked."""
    begin = PEM[:PEM.index("\n")]
    data = {"a": [f'{begin}\nName: "x', "It stays."], f"b {KEYS['github']}": {"c": PEM, "d": (1, 2.5, None, True)}}
    assert json.loads(secret_filter.hide_json(data)) == {"a": ["[hidden]", "It stays."], "b [hidden]": {"c": "[hidden]", "d": [1, 2.5, None, True]}}


def test_a_long_run_of_backslashes_is_fast():
    start = time.process_time()
    secret_filter.hide(PEM[:PEM.index("\n")] + "\nName: " + "\\" * 100_000 + "n")
    assert time.process_time() - start < 1
