# QuotaShield CLI — Work Log

> Older entries live in `master_plan/archive/work_log_archive_2026-12-21.md`. This file keeps the most recent 5 so reading it stays cheap; consult the archive only when you need history older than that.

## 2026-08-21 - Claude (Opus 5) - `sandglass ui`: the dashboard with working buttons

### 1. Context Snapshot
- **Goal**: a play button instead of typing `sandglass execute` — the dashboard was "more like a display".
- **State**: new `sandglass-cli/sandglass/webui.py` + `tests/test_webui.py`; `dashboard.py` (`live_key` arg, `_control_bar`, `_live_script`, account toggles), `cli.py` (`ui` command), README/user_manual/CHANGELOG.
- **Previous Blocker**: none.

### 2. Work Done
- **The 08-14 "static file, not a server" decision stands; this doesn't reverse it.** That objection was to a daemon running *alongside* your work. `ui` runs in the foreground, is the thing you are watching, and kills any run it started on Ctrl-C. What forced a server at all is unavoidable: a `file://` page cannot spawn a process, so buttons there would look enabled and do nothing.
- **The Run button is a remote control, not a second implementation** — it spawns `sandglass execute` as a child and streams stdout into the page. Deliberate: any reimplementation of the run loop would drift from the CLI, and this cannot.
- **Stop interrupts rather than terminates** (`CTRL_BREAK_EVENT` on Windows via `CREATE_NEW_PROCESS_GROUP`, SIGINT to the group elsewhere), because the CLI's own Ctrl-C handling is what leaves the queue intact; a killed process never gets to do it. 10s grace, then kill.
- **`localhost` is not a private address.** Any page in any tab can POST to `127.0.0.1:<port>` — same-origin blocks *reading* the reply, not sending the request. Hence a per-process key in the URL, an `Origin` check on top of it, and a `127.0.0.1` bind. Tests cover the refusals, not just the happy path, because that is the half that silently doesn't matter until it does.
- **`live_key` gates every control.** Without one the written file is byte-for-byte the old static page, meta refresh included — the buttons only exist when something is listening. The live page drops the meta refresh on purpose: it would discard log scroll position and button focus mid-click, so JS polls instead (state 1.2s by cursor, cards 6s by re-fetching this page and swapping `#cards` — one server-side source of truth for how a card looks).
- `print(flush=True)` on the URL line: piped to a file, block buffering meant the URL appeared only when the server exited.
- **Stop was only half-true on Windows until `_accept_break_as_interrupt`.** CTRL_BREAK_EVENT is the only console signal one process can send another without hitting itself (hence the child's own process group), but Python's *default* SIGBREAK action is to terminate outright — which skips `execute`'s `KeyboardInterrupt` handler and with it the stop-reason record and the "prompts remain in the queue" guarantee, so a stopped run would have looked like a crash to the next one. `execute` now maps SIGBREAK to `KeyboardInterrupt`. Caught by a flaky test, not by reading: `stop()` also returned before reaping a killed process, so `running` could still be True immediately after the caller was told it had stopped.
- **External providers got their own card, not four rows in the accounts list.** A Claude account is flat-rate with a quota that refreshes on a clock and the pool reaches for the next one by itself; a provider is metered, has a balance rather than a window, and is never touched unless a block asks by name. Listing them together would invite exactly the wrong reading ("deepseek is ready" ⇒ "work is going there"), so the card says metered and opt-in in words. Out-of-credit is visible **only** when the run itself regenerates the page — `execution_engine` now passes its live `provider_registry` into `dashboard.write`, because that state is per-run and deliberately never persisted, so any other process genuinely cannot know it and must not guess.

### 3. Next Steps (For the next agent)
- **Only smoke-tested against a real run once** (`sandglass execute` spawned, output streamed). The interesting case is untested by hand: what a multi-hour quota wait looks like in the page. The CLI drops its hourglass animation when stdout isn't a TTY, so it should be a handful of lines rather than thousands of frames — worth confirming on the first real overnight run.
- **A Queue card followed: show / lint / dry-run / why / clear.** The endpoint takes a **name from a fixed table, never an argument** — that is its whole security model, since any path from request text to argv would make this arbitrary command execution on an open port. Excluded on purpose: credential-handling commands (`setup-token`, `providers set`), `accounts --probe` (bills tokens), `update` (rewrites the running tool). Clear needs `confirm` server-side *and* arms-then-fires client-side, and is refused mid-run. A test asserts every allowlisted command has a button — a reachable endpoint no button uses is surface nobody is thinking about.
- **`_child_env` carries the package's parent on PYTHONPATH.** Found by a test, not by reading: a child inherits cwd set to the *project*, which drops the path entry that made the package importable when it was importable *because of* cwd (a source checkout run from its own directory). Both child spawns route through it now.
- Buttons deliberately stop at run/stop/park. `--once`, `--dry-run`, `--budget-usd` and per-block skip are all plausible next controls; none are wired. Providers have **no** park button on purpose — there is no `set_enabled` equivalent for them, and a block only reaches one by asking, so "disable" would be a new concept rather than a missing one. Worth reconsidering if provider routing ever becomes a default.
- Still true from the previous entry: **the Grok executor is not built**, and `master_plan/SYSTEM_MAP.md` is empty (0 bytes).

## 2026-08-21 - Claude (Opus 5) - Retry a block whose connection dropped, instead of killing the queue

### 1. Context Snapshot
- **Goal**: an overnight run stopped on `Connection lost mid-response. The response above may be incomplete.` — a failure about the network that took the rest of the night's queue with it.
- **State**: `claude_client.py` (`TransientConnectionError`, `_TRANSIENT_ERROR_MARKERS`, `_looks_like_transient_error`), `execution_engine.py` (`_execute_with_rotation` retry arm, `_sleep_with_animation(reason=)`), `cli.py` (`--connection-retries`, `--connection-wait`), `tests/test_execution_engine.py`.
- **Previous Blocker**: none.

### 2. Work Done
- **A fourth error category, because the right answer is a fourth one.** Quota → different account or wait on a clock; credit → different key or pay; plain error → stop, a human must look. None of those describe a reset socket, and the generic handler treating it as the third is why one blip cost a night. This one means: wait a few minutes and ask again, *unchanged*.
- **Classification runs after quota and credit, never before.** All three arrive as the CLI's one-line string with no status code, and `try again later` is in the transient markers — so a rate limit worded that way would have been retried three times into the same wall instead of rotating to an account with quota. Tests pin the ordering, not just the matching.
- **Budget is per block and reset on every call.** A blip on block 3 says nothing about block 4; a run-wide counter would leave a long queue with none left by the time it mattered.
- **5 min × 3 was chosen against the failure's own timescale**: these clear in seconds to minutes, so instant retry hits the same bad moment and an hourly one wastes the night; anything surviving 15 minutes is no longer a blip. Both are flags (`--connection-retries 0` restores the old behaviour).
- **Deliberately no ntfy on retry.** The exhausted-retries stop notifies through the existing error path. A 3am push about something already being handled is how notifications stop being read.
- Retry rejoins the interrupted session (the exception carries `session_id`, as the other two already did), so it continues the work rather than redoing it from cold.

### 3. Next Steps (For the next agent)
- **Unverified: the success-path variant.** "The response above may be incomplete" reads like the CLI can also *append* it to a response that otherwise succeeded — in which case the block would bank half its work and be cut as done. Only the error path is handled. Detecting it in a successful result needs care: matching the phrase anywhere in the text would false-positive on this very repo, whose work log now contains it. Wait for a real occurrence before guessing at a rule.
- Not exercised against a live drop yet — only unit tests. Worth watching the first real one for whether 5 minutes is actually enough.

## 2026-12-21 - Claude (Opus 5.5) - Get Sandglass running on Linux

### 1. Context Snapshot
- **Goal**: run Sandglass from a bash terminal on an Ubuntu machine, as it already does in PowerShell.
- **State**: docs only (`sandglass-cli/README.md`, `user_manual.md`, `context.md`); no Python changed.
- **Previous Blocker**: none.

### 2. Work Done
- **The code was already portable; the machine wasn't set up.** Every `os.name == "nt"` branch has a working POSIX side. Verified with the full suite (503 passed), a real one-block `execute`, and `ui` Run/Stop mid-block.
- **Dedicated venv plus a symlink in `~/.local/bin`, not pip or pipx.** Ubuntu refuses system-wide pip (PEP 668) and pipx needs sudo. Editable, so `sandglass update` still means `git pull`.
- **Installed the standalone `claude`** rather than linking the VS Code extension's copy, whose path changes with every extension update.

### 3. Next Steps (For the next agent)
- **Bug, any OS: a finished block with front matter but no heading is never cut**, so the next run repeats it. `queue_manager` strips the front matter before storing the text; `prompt_source.py:cut_block` then compares that with the raw block. Workaround: give the block a heading.
- **Most of `git status` here was line endings** (CRLF working tree, LF in git), which made `sandglass update` refuse. Fixed on this clone with `git config core.autocrlf input`, a per-clone setting: any other clone copied over from Windows needs it too.
- `ui` Stop ends the run and `claude`, but a shell command Claude had started (`sleep 60`) was still alive a second later. Not investigated.
- A missing `~/.sandglass/providers.json` logs a harmless "Could not re-read" warning on each block (`providers.py:refresh_parked`).

## 2026-12-21 - Claude (Opus 5.5) - Cut finished blocks that have front matter but no heading

### 1. Context Snapshot
- **Goal**: stop a finished block from staying in `future_prompts.md` and running again.
- **State**: `prompt_source.py` (`split_front_matter`, `cut_block`), `queue_manager.py`, `tests/test_skip_executed.py`; version 0.12.2.
- **Previous Blocker**: the bug listed in the previous entry's Next Steps; now fixed.

### 2. Work Done
- **One parser instead of two views of a block.** The import stripped front matter and the cut compared against the raw block. The parser moved from `QueueManager` to `prompt_source`, so both use the same rule.
- **It also hit blocks whose heading is under 8 characters** (`## Notes`), because those are too short to count as an identity and fall back to the text match.
- **The match is still exact**, so an unrecognised block is left alone rather than cutting a wrong one.

### 3. Next Steps (For the next agent)
- `already_executed` still cannot recognise a block without a heading. If a run is killed after the cut but before `queue.json` is updated, that block can still run again. Left as is: it requires positive evidence on purpose.

## 2026-12-21 - Claude (Opus 5.5) - Make the new-project CLAUDE.md/AGENTS.md template generic

### 1. Context Snapshot
- **Goal**: `sandglass new-claude-project` should give every project a reusable base, not ESaaS's rules.
- **State**: `sandglass-cli/sandglass/templates/CLAUDE.md` rewritten (~300 lines); `templates/prompt_tools/future_prompts.md` now empty.
- **Previous Blocker**: none.

### 2. Work Done
- **The template was never generic in git.** Every version since the first commit carried ESaaS/Flutter rules, and most matched this repo's own root `CLAUDE.md`. The cleanup remembered had not been committed.
- New shape: a "This project — FILL THIS IN" section that agents must not invent, then generic sections (order of work, file table, 20-minute test limit, queue rules, triggers). No deploy or database step and no approval gates; permissions are left to the runner (bypass).
- Removed two false claims: an automatic `UserPromptSubmit` prompt-logging hook (Sandglass installs none), and `history_prompts.md` (the file is `prompt_history.md`).
- **`future_prompts.md` template emptied:** a comment-only file is parsed as one block, so a fresh project's first `execute` would have sent the help text as a prompt. The guidance lives in `CLAUDE.md` now.

### 3. Next Steps (For the next agent)
- **`claude-md-update` now keeps the template's own "# This project" section** and refuses a source without one (`project_scaffold.update_claude_md_template`). Chosen over a confirm-the-diff prompt because a confirmation can be clicked through. The section is found by its heading text, so renaming that heading in the template breaks it; a test guards that.
- This repo's own root `CLAUDE.md`/`AGENTS.md` still hold the ESaaS content; left alone pending the owner's OK.

## 2026-12-21 - Claude (Opus 5.5) - Sandglass's own CLAUDE.md/AGENTS.md on the generic base

### 1. Context Snapshot
- **Goal**: replace the ESaaS rules this repo still carried with the generic template plus a filled-in "This project".
- **State**: root `CLAUDE.md` ≡ `AGENTS.md`; work log rotated (7 entries → `master_plan/archive/work_log_archive_2026-12-21.md`).
- **Previous Blocker**: none.

### 2. Work Done
- Root file = `sandglass-cli/sandglass/templates/CLAUDE.md` with its "This project" section replaced, so `claude-md-update` run here round-trips instead of being refused.
- The invariants that lived only in `context.md` (token stripping, opt-in routing, never PyPI, cut nothing without an exact match) are now under "Never break", where every agent reads them.

### 3. Next Steps (For the next agent)
- The generic rules point at `ROADMAP.md` and `count_blocks.py`, which this repo doesn't have; "This project" says so. Add them only if the repo adopts phased `### P<n>.<m>` blocks.
- When the template changes, refresh this file the same way (template + this repo's "This project" section), or the two drift apart.
