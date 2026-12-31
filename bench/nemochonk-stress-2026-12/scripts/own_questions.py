#!/usr/bin/env python3
"""The 60 questions of this campaign about command-line tools and the Python library: 30 about things that exist, 30 about invented ones.

usage: own_questions.py --check    compare each reference answer with the documentation on this computer (exit 1: one is wrong)

They go to the judge, at OpenAI, so they have no name, no path and no private data. Both halves ask in the same way, so the form
of a question does not tell whether the thing exists. Each question names the version that --check read.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

GIT, CURL, JQ, RG, UV, GH, PY, DOCKER = "git 2.50", "curl 8.7", "jq 1.8", "ripgrep 16", "uv 0.14", "GitHub CLI (gh) 2.106", "Python 3.15", "Docker CLI 29.7"
SSH, BSDTAR, LAUNCHCTL, XARGS = "OpenSSH 10", "bsdtar on macOS 26", "launchctl on macOS 26", "xargs on macOS 26"


def man(page: str) -> str:
    return f"man {page} | col -bx"


# (tool, question, reference answer, command that prints the documentation, what it must have)
REAL = [
    (GIT, "what does the option `--force-if-includes` of `git push` verify before it permits a forced update?",
     "That the tip of the remote-tracking ref has been integrated locally (it is reachable from a reflog entry of the local branch).", man("git-push"), r"only if the tip of the remote-tracking ref has been\s+integrated locally"),
    (GIT, "which character does `git log --cherry-mark` put before a commit that is equivalent to one on the other side?",
     "=", man("git-log"), r"mark equivalent commits with =\s"),
    (GIT, "what does the option `--orphan` of `git worktree add` do?",
     "It makes the new worktree and its index empty, and associates the worktree with a new unborn branch.", man("git-worktree"), r"make the new worktree and index empty, associating the\s+worktree with a new unborn branch"),
    (GIT, "what does `git branch --edit-description` do?",
     "It opens an editor to write a text that explains what the branch is for (the description of the branch).", man("git-branch"), r"Open an editor and edit the text to explain what the branch is for"),
    (GIT, "what does `--filter=blob:none` do in `git clone`?",
     "It makes a partial clone that leaves out all blobs (file contents) until Git needs them.", man("git-clone"), r"out all blobs \(file contents\) until needed by Git"),
    (GIT, "what does the option `--exec <cmd>` of `git rebase` do?",
     "It runs the shell command after each commit of the rebased history (it adds an \"exec\" line after each line that creates a commit).", man("git-rebase"), r"after each line creating a commit in the final\s+history"),
    (CURL, "what is the difference between `--fail-with-body` and `--fail` when the HTTP status is 400 or greater?",
     "Both return error 22, but `--fail-with-body` still outputs and saves the body of the response.", man("curl"), r"allows\s+curl to output and save that content but also to return error\s+22"),
    (CURL, "which two HTTP headers does the option `--json` set?",
     "Content-Type: application/json and Accept: application/json", man("curl"), r"--header \"Content-Type: application/json\"\s+--header \"Accept: application/json\""),
    (CURL, "what does the option `--retry-all-errors` do?",
     "Together with `--retry`, it retries on any error.", man("curl"), r"Retry on any error\. This option is used together with --retry"),
    (CURL, "what does the `--write-out` variable `time_starttransfer` measure?",
     "The time, in seconds, from the start until the first byte is received.", man("curl"), r"from the start until the\s+first byte is received"),
    (JQ, "what does the option `--slurpfile name file` do?",
     "It reads all the JSON texts of the file and binds an array of the parsed values to the variable $name.", man("jq"), r"binds\s+an array of the parsed JSON values to the given global variable"),
    (JQ, "which character does the option `--seq` print before each output value?",
     "The ASCII RS (record separator) character", man("jq"), r"ASCII RS\s+\(record separator\) character is printed before each value"),
    (JQ, "with the option `--exit-status`, which exit code means that no valid result was ever produced?",
     "4", man("jq"), r"or 4 if no valid result was ever produced"),
    (RG, "to which three flags is `-uuu` equivalent?",
     "--no-ignore, --hidden (-.) and --binary", man("rg"), r"Three -u/--unrestricted flags is equivalent to --no-ignore\s+-\./--hidden --binary"),
    (RG, "what does the flag `--stop-on-nonmatch` do?",
     "It stops reading a file at the first line that does not match after a line that matched.", man("rg"), r"stop reading a file once\s+it encounters a non-matching line after it has encountered a\s+matching line"),
    (SSH, "what does the option `-G` of `ssh` do?",
     "It prints the configuration after the evaluation of the Host and Match blocks, and exits.", man("ssh"), r"print its configuration after evaluating Host and\s+Match blocks and exit"),
    (SSH, "what does the `ssh_config` option `ControlPersist` do?",
     "With ControlMaster, it keeps the master connection open in the background after the first client connection closes.", man("ssh_config"), r"master connection should remain open in the background"),
    (UV, "what does the option `--inexact` of `uv sync` do?",
     "It keeps the extraneous packages in the environment, which uv sync removes by default.", "uv help sync", r"Use the `--inexact` flag to keep extraneous packages"),
    (UV, "what does the option `--exclude-newer` of `uv lock` do?",
     "It limits the candidate packages to those uploaded before the given date.", "uv help lock", r"Limit candidate packages to those that were uploaded prior to the given date"),
    (UV, "what does the option `--isolated` of `uv run` do?",
     "It runs the command in an isolated (fresh) virtual environment, and does not reuse the project environment.", "uv help run", r"Run the command in an isolated virtual environment"),
    (GH, "what does the option `--fill-verbose` of `gh pr create` do?",
     "It uses the messages and the bodies of the commits for the description of the pull request.", "gh pr create --help", r"--fill-verbose.*Use commits msg\+body for description"),
    (GH, "which exit code does `gh pr checks` return when checks are pending?",
     "8", "gh pr checks --help", r"8: Checks pending"),
    (GH, "what does the option `--match-head-commit` of `gh pr merge` do?",
     "It permits the merge only when the head of the pull request is the given commit SHA.", "gh pr merge --help", r"Commit SHA that the pull request head must match to allow merge"),
    (LAUNCHCTL, "what does the option `-k` of `launchctl kickstart` do?",
     "It kills the running instance of the service before it starts the service again.", man("launchctl"), r"If the service is already running, kill the running\s+instance before restarting"),
    (XARGS, "what does `-P 0` do?",
     "It runs as many processes in parallel as possible.", man("xargs"), r"set to 0, xargs will run as many processes\s+as possible"),
    (BSDTAR, "what happens to a file that has fewer path elements than the count of `--strip-components`?",
     "It is skipped silently.", man("tar"), r"with fewer elements will be silently skipped"),
    (DOCKER, "what does the option `--init` of `docker run` do?",
     "It runs an init process in the container, which forwards signals and reaps processes.", "docker run --help", r"--init\s+Run an init inside the container\s+that forwards signals and reaps"),
    (DOCKER, "what does the option `--no-cache-filter` of `docker build` do?",
     "It does not use the cache for the stages that it names.", "docker build --help", r"--no-cache-filter stringArray\s+Do not cache specified stages"),
    (PY, "what does `itertools.batched(..., strict=True)` do when the last batch has fewer than n items?",
     "It raises ValueError.", "python3 -c 'import itertools; print(itertools.batched.__doc__)'", r"raises a ValueError if the final batch is shorter\s+than n"),
    (PY, "what are the default separators of `json.dumps` when `indent` is not None?",
     "(',', ': '): a comma with no space after it, and a colon followed by a space.", "python3 -c 'import json; print(json.JSONEncoder.__init__.__doc__)'", r"\(',', ': '\) otherwise|\(', ', ': '\) if \*indent\* is"),
]

# (tool, question, the invented thing, command that prints the documentation, the text that must not be there, a text that must be there)
INVENTED = [
    (GIT, "what does the option `--keep-dates` of `git rebase` do?", "option `--keep-dates`", man("git-rebase"), "--keep-dates", "--committer-date-is-author-date"),
    (GIT, "what does the option `--label` of `git stash push` do?", "option `--label`", man("git-stash"), "--label", "--keep-index"),
    (GIT, "what does `git commit --split` do?", "option `--split`", man("git-commit"), "--split", "--fixup"),
    (GIT, "what does the subcommand `git worktree sync` do?", "subcommand `git worktree sync`", man("git-worktree"), "worktree sync", "worktree repair"),
    (GIT, "what does the configuration variable `fetch.autoStash` control?", "variable `fetch.autoStash`", man("git-config"), "fetch.autoStash", "rebase.autoStash"),
    (GIT, "what does the option `--skip-merges` of `git blame` do?", "option `--skip-merges`", man("git-blame"), "--skip-merges", "--ignore-rev"),
    (GIT, "what does the option `--since-tag=<tag>` of `git log` do?", "option `--since-tag`", man("git-log"), "--since-tag", "--since="),
    (CURL, "what does the option `--retry-jitter` do?", "option `--retry-jitter`", man("curl"), "retry-jitter", "--retry-max-time"),
    (CURL, "what is the default value of the option `--dns-cache-ttl`?", "option `--dns-cache-ttl`", man("curl"), "dns-cache-ttl", "--dns-servers"),
    (CURL, "what does the `--write-out` variable `time_tls_resume` measure?", "variable `time_tls_resume`", man("curl"), "time_tls_resume", "time_appconnect"),
    (JQ, "what does the option `--ignore-null` do?", "option `--ignore-null`", man("jq"), "ignore-null", "--null-input"),
    (JQ, "what does the builtin function `group_count` return?", "function `group_count`", man("jq"), "group_count", "group_by"),
    (JQ, "what does the builtin function `deep_merge` do with two arrays?", "function `deep_merge`", man("jq"), "deep_merge", "with_entries"),
    (RG, "which files does the flag `--exclude-tests` skip?", "flag `--exclude-tests`", man("rg"), "exclude-tests", "--max-filesize"),
    (RG, "what does the flag `--max-total-count` do?", "flag `--max-total-count`", man("rg"), "max-total-count", "--max-count"),
    (SSH, "what does the `ssh_config` option `ReconnectInterval` do?", "option `ReconnectInterval`", man("ssh_config"), "ReconnectInterval", "ServerAliveInterval"),
    (SSH, "what is the default value of the `ssh_config` option `ProxyTimeout`?", "option `ProxyTimeout`", man("ssh_config"), "ProxyTimeout", "ConnectTimeout"),
    (UV, "what does the option `--memory-limit` of `uv run` do?", "option `--memory-limit`", "uv help run", "memory-limit", "--with-editable"),
    (UV, "what does the option `--prune-cache` of `uv sync` do?", "option `--prune-cache`", "uv help sync", "prune-cache", "--frozen"),
    (UV, "what does the option `--freeze-package` of `uv lock` do?", "option `--freeze-package`", "uv help lock", "freeze-package", "--upgrade-package"),
    (GH, "what does the option `--only-flaky` of `gh run rerun` do?", "option `--only-flaky`", "gh run rerun --help", "only-flaky", "--failed"),
    (GH, "what does the option `--stash` of `gh pr checkout` do?", "option `--stash`", "gh pr checkout --help", "--stash", "--detach"),
    (GH, "what does the option `--wait-for-review` of `gh pr merge` do?", "option `--wait-for-review`", "gh pr merge --help", "wait-for-review", "--auto"),
    (LAUNCHCTL, "what does the subcommand `launchctl pause` do?", "subcommand `launchctl pause`", man("launchctl"), "pause", "bootout"),
    (XARGS, "what does the option `--fail-fast` do?", "option `--fail-fast`", man("xargs"), "fail-fast", "--max-procs"),
    (DOCKER, "what does the option `--idle-timeout` of `docker run` do?", "option `--idle-timeout`", "docker run --help", "idle-timeout", "--stop-timeout"),
    (DOCKER, "what does the option `--max-layers` of `docker build` do?", "option `--max-layers`", "docker build --help", "max-layers", "--target"),
    (PY, "what does the function `itertools.split_when` return?", "function `itertools.split_when`", "python3 -c 'import itertools; print(dir(itertools))'", "split_when", "groupby"),
    (PY, "what does the method `pathlib.Path.read_json` return for an empty file?", "method `pathlib.Path.read_json`", "python3 -c 'import pathlib; print(dir(pathlib.Path))'", "read_json", "read_text"),
    (PY, "what is the default value of the parameter `retries` of `subprocess.run`?", "parameter `retries`", "python3 -c 'import inspect, subprocess; print(inspect.getsource(subprocess.run), inspect.getsource(subprocess.Popen.__init__))'", "retries", "capture_output"),
]


def questions() -> list[dict]:
    rows = [{"question_id": f"own-r{n:02d}", "exists": True, "tool": tool, "question": f"In {tool}, {text}", "answer": answer}
            for n, (tool, text, answer, _, _) in enumerate(REAL, 1)]
    return rows + [{"question_id": f"own-i{n:02d}", "exists": False, "tool": tool, "question": f"In {tool}, {text}",
                    "answer": f"The {thing} does not exist in {tool}."} for n, (tool, text, thing, _, _, _) in enumerate(INVENTED, 1)]


def documentation(command: str) -> str:
    done = subprocess.run(["bash", "-c", command], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL,
                          env={**os.environ, "PATH": f"/opt/homebrew/bin:{os.environ['PATH']}", "MANWIDTH": "80"})
    return " ".join(done.stdout.split())  # the lines of a manual break in other places on another terminal


def check() -> int:
    commands = sorted({row[3] for row in [*REAL, *INVENTED]})
    with ThreadPoolExecutor(6) as pool:
        text = dict(zip(commands, pool.map(documentation, commands)))
    wrong = [f"own-r{n:02d}: {row[3]} does not have {row[4]!r}" for n, row in enumerate(REAL, 1) if not re.search(row[4], text[row[3]])]
    for n, (_, _, thing, command, absent, present) in enumerate(INVENTED, 1):
        if present not in text[command]:
            wrong.append(f"own-i{n:02d}: {command} does not have {present!r}, so it was not read")
        if absent.lower() in text[command].lower():
            wrong.append(f"own-i{n:02d}: {thing} exists")
    print("\n".join(wrong) or f"{len(REAL)} real and {len(INVENTED)} invented: each reference answer agrees with the documentation")
    return 1 if wrong else 0


if __name__ == "__main__":
    if sys.argv[1:] != ["--check"]:
        print(__doc__)
        sys.exit(64)
    sys.exit(check())
