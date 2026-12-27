"""The format of the questions and the answers on the live page: format.js in node with a false screen (rig_live_format.js)."""
import hashlib
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

LIVE = Path(__file__).resolve().parents[1] / "scripts/rig-live"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def run(*calls, library="false"):
    done = subprocess.run(["node", str(Path(__file__).with_name("rig_live_format.js")), str(LIVE / "format.js"), library],
                          input=json.dumps(calls), capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def one(name, text, code=False):
    return run([name, text, code])["before"][0]


def math(tex, block=False):
    return f'<span class="formula{" block" if block else ""}"><math{" class=" + chr(34) + "block" + chr(34) if block else ""}>{tex}</math></span>'


@pytest.mark.parametrize("text, wanted", [
    ("mass $m$ here", f"mass {math('m')} here"),
    ("mass $\\Delta P_z $ here", f"mass {math(chr(92) + 'Delta P_z')} here"),
    ("\\(a+b\\) and $$c$$", f"{math('a+b')} and {math('c', True)}"),
    ("it costs $5 and $10 now", "it costs $5 and $10 now"),
    ("in \\tau_{0}=8\\times10^{-16}s, then", f"in {math(chr(92) + 'tau_{0}=8' + chr(92) + 'times10^{-16}s')}, then"),
    ("(9/2) \\hbar \\omega , 10", f"(9/2) {math(chr(92) + 'hbar')} {math(chr(92) + 'omega')} , 10"),
    ("is \\left( a + b \\right)^{2}.", f"is {math(chr(92) + 'left( a + b ' + chr(92) + 'right)^{2}')}."),
    ("bad \\unknown word", "bad <span class=\"formula\">\\unknown</span> word"),
    ("open \\frac{1}{2 of", "open \\frac{1}{2 of"),
    ("X^{0} and 10^-9 and C_i, a_b_c, my_var, a^b", "X<sup>0</sup> and 10<sup>-9</sup> and C<sub>i</sub>, a_b_c, my_var, a^b"),
    ("say \"\\n\" now", "say \"\\n\" now"),
    ("**all $x$** and `a_i` and 2**3 or 3**4", f"<strong>all {math('x')}</strong> and <code>a_i</code> and 2**3 or 3**4"),
    ("*Lemma 1* on 2 * 3 * 4, f(*a, *b) and 2.08*1e-1*x", "<em>Lemma 1</em> on 2 * 3 * 4, f(*a, *b) and 2.08*1e-1*x"),
    ("<img src=x onerror=alert(1)>", "&lt;img src=x onerror=alert(1)>"),
])
def test_the_text_in_a_line(text, wanted):
    assert one("inline", text) == wanted


def test_a_matrix_with_no_sign_around_it():
    tex = "\\begin{pmatrix}\n0 & 1\\\\\n1 & 0\n\\end{pmatrix}"
    assert math(tex.replace("&", "&amp;"), True) in one("blocks", f"Note:\n{tex}\nend")


@pytest.mark.parametrize("text, wanted", [
    ("of the form $V(r) = 1/2 m \\ome…", "of the form …"), ("it costs $5 and more…", "it costs $5 and more…"),
    ("where \\sigma_{\\mu}=\\…", "where …"), ("mass $m$ of a bo…", f"mass {math('m')} of a bo…"), ("mass $m$", f"mass {math('m')}")])
def test_a_name_that_was_cut_in_a_formula(text, wanted):
    assert one("name", text) == wanted


def test_the_blocks():
    text = "# Head\n\nFirst line\nsecond line\n\n- one\n- **two**\n  goes on\n  - deep\n3. three\n\n| a | b |\n|---|---|\n| 1 | $x$ |\n\nend"
    assert one("blocks", text) == (
        '<h4>Head</h4><p>First line\nsecond line</p><ul><li>one</li><li><strong>two</strong>\ngoes on</li><li class="deep">deep</li></ul>'
        '<ol><li value="3">three</li></ol><div class="scroll"><table><tr><th>a</th><th>b</th></tr>'
        f"<tr><td>1</td><td>{math('x')}</td></tr></table></div><p>end</p>")


def test_a_block_of_code_and_its_colors():
    text = "Use:\n```python\ndef f(a_i):  # $x$ <b>\n    return 'if' + 12\n```\nDone"
    assert one("blocks", text) == (
        '<p>Use:</p><pre class="code"><span class="key-word">def</span> f(a_i):  <span class="comment"># $x$ &lt;b></span>\n'
        '    <span class="key-word">return</span> <span class="string">\'if\'</span> + <span class="number">12</span></pre><p>Done</p>')
    assert one("blocks", "```cpp\nreturn 1;\n```") == '<pre class="code">return 1;</pre>'
    assert one("blocks", "```\nif x") == '<pre class="code"><span class="key-word">if</span> x</pre>'  # the answer was cut
    assert one("highlight", '"""a\nif""" "no end') == '<span class="string">"""a\nif"""</span> <span class="string">"no end</span>'


def test_a_coding_problem():
    text = "### Question:\nFind it.\n\nInput\n\nN M\nC_1 \\ldots C_N\n\nSample Input 1\n\n3 2\na_b **c** $d$\n\nExample 1:\n\nInput: s = 1"
    assert one("blocks", text, True) == (
        "<h4>Question:</h4><p>Find it.</p><h4>Input</h4><p>N M\nC<sub>1</sub> " + math("\\ldots") + " C<sub>N</sub></p>"
        '<h4>Sample Input 1</h4><pre class="code">3 2\na_b **c** $d$</pre><h4>Example 1:</h4><p>Input: s = 1</p>')
    assert "<h4>" not in one("blocks", "Input\n\nN M")


def test_the_lists_of_a_coding_problem():
    assert one("blocks", "- one\n\n- two\n\n\nend") == "<ul><li>one</li><li>two</li></ul><p>end</p>"
    assert one("blocks", "So:\n\n-\nThe plane.\n\n- \nx = n\n\nend", True) == "<p>So:</p><ul><li>The plane.</li><li>x = n</li></ul><p>end</p>"
    assert one("blocks", "-\n- a\n-", True) == "<p>-</p><ul><li>a</li></ul><p>-</p>"


def test_code_with_no_fence_in_a_coding_test():
    text = "Complete the function.\n\nfrom typing import List\n\ndef f(x):\n    return x"
    found = one("blocks", text, True)
    assert found.startswith('<p>Complete the function.</p><pre class="code"><span class="key-word">from</span> typing') and found.endswith("x</pre>")
    assert "<pre" not in one("blocks", text)


def test_the_options_of_a_question():
    text = "Which one?\n\nA. one\ntwo\nB. $x$\nC. three \n\nD. four\n\nAnswer with just the letter."
    assert one("options", text) == {"stem": "Which one?", "options": [["A", "one\ntwo"], ["B", "$x$"], ["C", "three"], ["D", "four"]]}
    assert one("options", "Which?\n(A) one\n(B) two\nAnswer with just the letter.")["options"] == [["A", "one"], ["B", "two"]]
    assert one("options", "A. Smith wrote it.\nWhy?\nA. one\nB. two") == {"stem": "A. Smith wrote it.\nWhy?", "options": [["A", "one"], ["B", "two"]]}
    for text in ("No option", "A. only one", "B. two\nC. three", ""):
        assert one("options", text) is None


def test_the_library_loads_only_for_a_formula_and_once():
    assert run(["inline", "no formula, X^{0}", False])["scripts"] == []
    found = run(["inline", "$x$", False], ["blocks", "$y$", False], library="late")
    assert found["before"] == ['<span class="formula">$x$</span>', '<p><span class="formula">$y$</span></p>']
    assert found["after"] == [math("x"), f"<p>{math('y')}</p>"] and found["scripts"] == ["/temml.min.js"]


def test_a_library_that_did_not_load_leaves_the_text_and_is_asked_again():
    found = run(["inline", "$x$", False], library="lost")
    assert found["after"] == ['<span class="formula">$x$</span>'] and found["scripts"] == ["/temml.min.js"] * 2


@pytest.mark.parametrize("text", ["$" * 30000, "**a" * 15000, "\\left( " * 8000, "`" * 30001, "- " * 20000, "a_" * 20000, "\\begin{a}" * 5000,
                                  "|" * 30000 + "\n|-|", "A. a\n" * 10000, "'" * 30001, " " * 60000 + "x", "\\frac{" * 8000, "x^{" * 20000])
def test_a_strange_text_does_not_stop_the_page(text):
    start = time.monotonic()
    run(["inline", text, True], ["blocks", text, True], ["options", text, True], ["highlight", text, True])
    assert time.monotonic() - start < 3


def test_the_library_is_the_recorded_file():
    recorded = re.search(r"`temml.min.js` \| .*?SHA-256 `([0-9a-f]{64})`", (LIVE / "README.md").read_text())
    assert recorded and hashlib.sha256((LIVE / "temml.min.js").read_bytes()).hexdigest() == recorded[1]
    code = ("const temml = new Function(`${require('fs').readFileSync(process.argv[1], 'utf8')}\\nreturn temml;`)();"
            "const show = tex => temml.renderToString(tex, {throwOnError: true, trust: false});"
            "console.log(show('\\\\frac{1}{2}')); for (const tex of ['\\\\href{javascript:alert(1)}{x}', '\\\\includegraphics{http://x.example/a.png}'])"
            "try { console.log('BAD', show(tex)); } catch { console.log('refused'); }")
    done = subprocess.run(["node", "-e", code, str(LIVE / "temml.min.js")], capture_output=True, text=True, timeout=30)
    assert "<mfrac>" in done.stdout and done.stdout.count("refused") == 2 and "BAD" not in done.stdout, done.stdout + done.stderr
