---
name: rig-disk-cleanup
description: Use when the Mac Studio rig or the MacBook is low on disk, before a campaign that downloads weights, when a download or a queue's disk guard (DISK_MIN_GB) fails, or when the user asks what can be deleted, for cleanup candidates, or to free space. Covers Hugging Face caches, prefix-cache entries, engine KV caches (oMLX, MTPLX, mlx-serve, ds4), recordings of the live page, runtimes under ~/.local/opt, Docker and tool caches.
---

# Rig disk cleanup

## Overview

List deletion candidates with codes, let the user choose codes, then delete only those codes. The scripts never
delete without `--do`, and they check each code again just before deletion. Python 3.9 stdlib only, so they run on
the rig (`/usr/bin/python3` 3.9) and on the MacBook.

## Run it

| Where the disk is | Scan (read-only) | Delete chosen codes |
|---|---|---|
| This Mac | `python3 .claude/skills/rig-disk-cleanup/scripts/disk_scan.py --json /tmp/rdc-scan.json` | `python3 .claude/skills/rig-disk-cleanup/scripts/disk_delete.py --scan /tmp/rdc-scan.json A1 A3` |
| The rig, from the MacBook | `bash .claude/skills/rig-disk-cleanup/scripts/remote.sh vitor@mac-studio scan` | `bash .claude/skills/rig-disk-cleanup/scripts/remote.sh vitor@mac-studio delete A1 A3` |

`remote.sh` copies the scripts, `keep.txt` and the drivers manifest to `~/.cache/rig-disk-cleanup` on the host (mode 700) on each call and
keeps the scan JSON there, so `delete` always reads that host's latest scan. Extra `scan` arguments pass through.

The dry run prints each code with the bytes it would free and a projected free space. Sizes are rounded to 0.1 GB.
Add `--do` to the delete command only after the dry run shows the plan you expect. `--repo` (default
`~/LocalProjects/macstudio-local-llm`, or `$RIG_REPO`) is the checkout whose launchers and docs the scan reads.
On the MacBook, pass `--repo` with the path of the checkout or worktree you work in.

## Workflow

1. Scan. Show the user the three tables (A, M, N) with the codes, sizes and reasons, and the free space.
2. Wait for the user to name codes ("apagar A", "A1 A3", "A exceto A2"). Expand "A" to every A code in this scan.
3. Run the delete without `--do`. If the plan differs from what the user approved, stop and say so. Give the user the
   projected free space from the dry run.
4. Run it with `--do`. Report the free space before and after, and every SKIP line with its reason.
5. For each weight that you deleted, remove its row from `tools/scripts/rig-weights.tsv`. That file says why each weight
   outside the drivers is on the rig, so read it before you recommend a code.
   Then run `python3 tools/scripts/rig_weights_check.py` on the rig: it lists a row whose weight is gone.
6. When the user says "keep X", add a line to `keep.txt` (`[host:]<glob relative to ~><TAB><reason>`; `macstudio:`
   limits it to the rig) and record the decision in the docs that describe X. Name the item in the reason, never a
   scan code: codes change with each scan.

## What the codes mean

- **A** — nothing outside old campaign results names it, and it can be downloaded or rebuilt.
- **M** — a doc names it (a rollback or an option), it was built on this machine, it changed in the last 14 days,
  it is a runtime, it is Docker Desktop data, it is an engine KV cache in a checkout where a campaign runs, or it is a recording of the live page. Delete an M code only when the user names that code.
- **N** — keep: in `keep.txt`, an official driver (see below), used by a running process or open file, named by a launcher in `tools/scripts` or `~/rig-drivers`, named
  by a running campaign's folder, or a download still writing. `disk_delete.py` refuses N codes.

## Official drivers: never delete

User decision of 2026-12-23. These items are not part of a disk cleanup, in any category and by any method:

- `~/rig-drivers/`: the weights, drafts, adapters and launchers of the official drivers.
- `~/.cache/huggingface/hub/models--<org>--<repo>` of each repository in
  [`tools/scripts/rig-drivers/manifest.tsv`](../../../tools/scripts/rig-drivers/manifest.tsv). These folders hold the
  links that the launchers load.

The scripts read the manifest of the checkout and the copy in `~/rig-drivers/`, so a new driver needs no line in
`keep.txt`. The rule covers the whole repository folder, with the quants that no driver uses. Background:
[`docs/official-drivers.md`](../../../docs/official-drivers.md).

## Engine KV caches

The scan lists the KV caches that the engines write to disk, one code for each campaign folder and engine:

| Engine | Folder | Deleted |
|---|---|---|
| oMLX | `<checkout>/bench/*/logs/omlx/<run>/cache` | the `cache` folder; the run's logs, settings and stats stay |
| MTPLX | `<checkout>/bench/*/logs/mtplx/<run>/ssd-session-cache` | the same |
| mlx-serve, oMLX, ds4 | `~/.mlx-serve/kv-cache`, `~/.omlx/cache`, `~/.ds4/engine-updates-kv` | the contents; the folder stays |

It reads the `--repo` checkout and all its git worktrees. A live run is N: its server has a file open, a command line
names it, or its cache changed in the last 10 min. The finished runs of a running campaign are M. Delete them in a pause
of the queue (`idle-gate` in its `start.log`), not during a speed test. If a campaign sets `QWEN38_OMLX_RUN_ID` or
`QWEN38_MTPLX_RUN_ID` to reuse a cache between boots, add that run folder to `keep.txt` first.
The Splash caches in `getconf DARWIN_USER_CACHE_DIR` are not listed: no launcher here uses `--persistent-cache`.

## Recordings of the live page

The scan lists each folder of `~/.local/share/rig-recordings/`, one code for each campaign, also below `--min-gb`. They are the logs that the live page plays
([what they have](../../../tools/bench/README.md#the-recordings)).

- **M, never A:** nothing makes a recording again, because a new run gives other measurements. Tell the user this before the delete.
- **N** while the campaign runs or holds the rig, or when the copy changed in the last 10 min.
- **The reason says if it is the only copy.** While the worktree exists, the two share their blocks on APFS, so the delete frees little.
  When it is the only copy, the page does not show the campaign after the delete. The results in git stay.
- **To free the space of a worktree** and keep its recordings: run `rig save <campaign>`, read its answer, and only then remove the worktree.
  `git worktree remove` deletes `logs/` with no warning.

## Traps the scripts handle (do not redo them by hand)

| Trap | What goes wrong by hand |
|---|---|
| Shared HF layout: `snapshots/` link into `~/.cache/huggingface/hub/blobs/xx/<sha>` | `du` shows the model folder as almost empty; deleting the folder frees nothing and leaves orphan blobs. |
| Blobs that two models share | Deleting all blobs a model links to breaks the other model. Only exclusive blobs go. |
| APFS clones (`cp -c`, e.g. `~/.cache/hf-keep`) | Deleting a clone or its source frees little; the space stays shared. |
| Launcher dependencies (a runtime or draft not in the model folder) | `serve-flashnext-splash.sh` runs `--offline`; deleting the DFlash2 draft or the launcher's Splash breaks the user's server. |
| A running queue or campaign | `pgrep -f` with the pattern in your own command matches itself; the scan reads queue cwd from `lsof` instead. |

## Common mistakes

- Deleting with `rm -rf` from the scan table instead of `disk_delete.py`: it skips the checks and the blob handling.
- Reusing an old scan: delete refuses a scan older than 6 h or from another host. Scan again.
- An A item that a campaign needs, such as an eval dataset: the scan misses it when the campaign's scripts do not name
  the dataset (LiveCodeBench in `battery.sh`), and it does not read campaigns that are not running yet. Check the
  pending lines of the running `queue.txt` too. When the user names the next campaign, grep its `plan.md` for each A
  item before the delete.
- Deleting while a campaign downloads: an `.incomplete` file that changed in the last 10 min makes the model N.
- Docker Desktop data: never delete `~/Library/Containers/com.docker.docker` by hand; use Docker Desktop.
- When A and M are too small for the need, look outside the scan roots with `du -xhd1 ~ | sort -h` and report;
  do not add new delete roots on the fly.

Tests: `python3 -m pytest .claude/skills/rig-disk-cleanup/tests`.
