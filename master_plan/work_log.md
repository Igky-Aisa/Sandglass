# QuotaShield CLI — Work Log

> Older entries live in `master_plan/archive/work_log_archive_2026-08-23.md`. This file keeps the most recent 5 so reading it stays cheap; consult the archive only when you need history older than that.

## 2026-09-11 - Sonnet 5 - Dashboard's progress card: reordered, shortened, ETA added

### 1. Context Snapshot
- **Goal**: Operator asked for the Overall Progress card to be shorter/horizontal, moved to the top of the page, and to get an ETA.
- **State**: `sandglass/dashboard.py` (`_eta_text`, `_format_duration`, `generate`), `tests/test_dashboard.py`.
- **Previous Blocker**: None — no ETA had ever existed in the dashboard; confirmed via `git log --all --grep=eta` before building it fresh.

### 2. Work Done
- Replaced the 168px conic-gradient ring + `.stat-row` with a slim `.progress-track` bar and a compact stat row — same information, far less vertical space, and it now reads left-to-right instead of needing its own visual anchor.
- Card order in `generate()`'s template changed: Overall progress now renders before Status. It's the thing worth glancing at during a live run; the status pill is secondary.
- `_eta_text` computes pace from the gaps between the **last 10** `completed_at` timestamps in `.sandglass/history.json` (not the markdown `prompt_history.md` `throughput()` reads — a different, execution-engine-owned file), rather than one block's own duration, which swings too wildly (retries, quota waits, provider switches) to trust alone. Multiplies the average gap by `remaining` for an ETA seconds figure, formats as `~1h 20m`, and states an absolute `(around HH:MM UTC)`. Returns `""` — card omits it entirely — below 2 completions or when nothing remains.

### 3. Next Steps (For the next agent)
- The 10-completion window is a guess at "recent enough to reflect current conditions." If ETAs look wildly wrong in practice (e.g. right after a provider/account switch skews the average), consider weighting toward the most recent few instead of a flat window.

## 2026-09-11 - Opus 5 - Park reached the file but never the running queue

### 1. Context Snapshot
- **Goal**: Parking an account mid-run did nothing, and the closed account it should have avoided then killed a 20-block queue.
- **State**: `sandglass/accounts.py` (`refresh_enabled`, `mark_unusable`), `providers.py` (`refresh_parked`), `claude_client.py` (`AccountUnusableError`), `execution_engine.py` (`_honour_parking`).
- **Previous Blocker**: None. The button was writing the file correctly all along.

### 2. Work Done
- **The button was never broken; the reader was.** `AccountPool` is loaded once in `ExecutionEngine.__init__` and lived in for hours, so a flag written at 02:25 could not reach a run started at 02:24. Proven from the timestamps: `accounts.json` mtime 02:25:22, `last_run.json` `started_at` 02:24:52, rotation onto the parked account at 04:30. Anything that only re-reads at startup is a button that works tomorrow.
- **`advance()` refreshes first** — one choke point every rotation passes through, so no future caller can forget. The per-block `_honour_parking` covers the other half: an account parked *while in use*. Mid-block switching was deliberately not attempted; it throws away the block's work.
- **Only `enabled` is re-read.** Tokens would mean rotating a credential under a running block; exhaustion would mean the file overruling the process that actually discovered it. Both are the kind of "while we're here" that turns a small fix into an incident.
- **Parked-everything stops, spent-everything waits.** `all_parked()` exists to keep those apart — `earliest_reset()` returns None for a parked pool, and the quota path would have polled all night for a change nobody was going to make.
- **`AccountUnusableError`**: an org-disabled / revoked / closed account is neither quota (no clock) nor transient (retrying buys the same refusal). Dropped in memory for the run only — writing `enabled: false` into the user's accounts file on the strength of one error string is a bigger decision than it looks — then named in the summary with the command to park it permanently.

### 3. Next Steps (For the next agent)
- `_ACCOUNT_UNUSABLE_MARKERS` is string-matched against the CLI's one-line error, like every other classifier here. If Anthropic rewords the org-disabled message, the queue goes back to stopping. Worth re-checking against a live refusal.
- The accounts file is re-read once per block; a long block means a park waits for it. If that ever matters, the next step is checking between the retry attempts inside a block, not mid-request.

## 2026-09-11 - Opus 5 - A CLINE: STOP sliced by the scan window re-opened the money-path leak

### 1. Context Snapshot
- **Goal**: Explain why Azymetrix's P19.03 — `**CLINE: STOP** ... Never external` — was dispatched to DeepSeek, and close it.
- **State**: `sandglass/queue_manager.py` (`_marker_match`, `refuses_external`), `providers.py` (`known_model`), `execution_engine.py` (`_resolve_provider`), `cli.py` (lint).
- **Previous Blocker**: Resolved. 0.10.0's negation list was correct and was never consulted.

### 2. Work Done
- **Root cause: the 300-char window sliced the marker, not the block.** `_external_defaults` matched against `text[:300]`; P19.03's `**CLINE: STOP**` begins at character 290, so the regex saw `**CLINE: STO`. A half-read marker is not a non-match — it is a *different value*, and `STO` missed `_CLINE_NEGATIONS` by one letter, then sailed through `resolve_model`'s pass-anything-through. The window now bounds where a marker may **start** (`_marker_match`); `TIER:` had the same latent bug, silently dropping the tier.
- **Measured, not assumed**: of 37 externally-routed completions in Azymetrix's `.sandglass/history.json`, 14 were blocks that forbid it — 11 dated 2026-08-14/15 (before the negation list existed, any marker position) and exactly three after it, at chars 290/292/292. Only boundary-straddling blocks leaked post-0.10.0, which is the signature that identified the cause.
- **Fail closed on unknown values** (`Provider.known_model`): a tier, a listed model, or a vendor prefix routes; anything else warns and stays on Anthropic. `resolve_model` stays permissive because it runs *after* the decision — that split is the point.
- **`refuses_external` is checked at parse, run and lint time**, and outranks `provider:` front matter and a vendor-prefixed `model:`. Run-time is what makes it retroactive: `queue.json` stores the provider decided at import, so a queue captured by the old parser would otherwise still route. Azymetrix's queue is empty, so nothing there needs re-importing.

### 3. Next Steps (For the next agent)
- The 11 pre-0.10.0 leaks are history, not a live defect — but Azymetrix ran money-path blocks (P7.x duplicate-order prevention, compensation/unwind, the Binance two-step gap) on DeepSeek on 2026-08-14/15. Worth an audit *there*, not here, of what those blocks wrote.
- `_TIER_SCAN_CHARS` stays 300. A positive marker past it is ignored, which fails safe; a refusal past it is honoured anyway, since `refuses_external` scans the whole block. If that window ever widens, re-check that prose can't be mistaken for a marker.

## 2026-09-11 - Opus 5 - Providers can be parked, same as accounts

### 1. Context Snapshot
- **Goal**: Give DeepSeek the on/off switch every Anthropic account already has, in the CLI and on the dashboard.
- **State**: `sandglass/providers.py`, `cli.py`, `webui.py`, `dashboard.py`, `execution_engine.py`; tests in `test_providers.py`, `test_webui.py`, `test_dashboard.py`.
- **Previous Blocker**: None.

### 2. Work Done
- **Parked state lives in `providers.json` beside the key, not in `.sandglass/`** — same split as a disabled account: exhaustion expires on a clock, an instruction must not, and a flag cleaned away with run state would resume spending money with nobody having said so. Credit exhaustion stays per-run; only the deliberate switch is persisted.
- **`key_for()` returns None when parked**, rather than each caller learning a new state. Every consumer already falls back to Anthropic on "no key", so one line covered the engine, the CLI and the card — and it also beats a key sitting in `$DEEPSEEK_API_KEY`, which otherwise would have quietly undone a parking.
- **No last-one-standing guard**, unlike `accounts.set_enabled`. All-off is coherent here: it means everything runs on Anthropic, which is what an unconfigured machine does. Copying the account guard would have forbidden the most obvious use of the feature.
- **`providers set` on a parked vendor warns instead of un-parking**, and carries the flag across the entry rewrite (it rewrites the whole entry, so the flag had to be lifted out and put back explicitly — the easy version of this change would have silently re-enabled a vendor on every key update).
- Three states now read differently on purpose: parked (a decision), out of credit (top it up), no key (configure it). Conflating the first with the last was the pre-existing wording trap.

### 3. Next Steps (For the next agent)
- `tests/test_webui.py::test_a_read_only_command_runs_and_returns_its_output` times out under the full suite on this machine but passes alone in 24s — it spawns a real `sandglass queue list` subprocess, and Windows' cold Python start overruns the client's socket timeout when the box is loaded. Unrelated to these edits (it failed the same way on a run started before them). If it keeps flapping, lengthen that test's HTTP timeout rather than the command.
- Parking is per-machine, not per-project. If a project ever needs "never external here", that is a different switch and should probably live in the repo, not `~/.sandglass/`.

## 2026-08-14 - Claude (Sonnet 5) - `sandglass dashboard` + `phase:` front matter

### 1. Context Snapshot
- **Goal**: A visual, "modern dashboard" alternative to `Progress.md`'s text summary — overall progress, title, and a per-phase breakdown where phases exist — installed alongside every project like the rest of the `master_plan/`/`prompt_tools/` scaffolding, kept simple (no server, no bat-script trickery a browser button can't run anyway).
- **State**: New `sandglass-cli/sandglass/dashboard.py`; `prompt_source.py` (`phase_breakdown`), `queue_manager.py`/`models.py` (`phase` front-matter field), `execution_engine.py` (auto-regenerate hook), `cli.py` (`dashboard` command). New `tests/test_dashboard.py`; `phase_breakdown` tests added to `tests/test_prompt_source.py`.
- **Previous Blocker**: none.

### 2. Work Done
- **Static file, not a server** — settled after discussing the "button that closes/reopens via a .bat" idea: a browser button can't spawn a local process regardless (sandboxing), and a live server is one more background thing to manage. Instead the file is rewritten after every completed block (same hook `Progress.md`'s update already uses) and the page itself carries `<meta http-equiv="refresh">`, so a tab left open catches up with zero clicks and zero extra processes.
- **`phase:` reuses the existing front-matter mechanism** (`_HEADER_KEYS` in `queue_manager.py`, alongside `model:`/`effort:`/`isolate:`/`provider:`) rather than inventing a second convention. The done-count trick: a cut block's raw text (front matter included) survives verbatim inside the fenced quote `prepend_to_history` writes, so `phase_breakdown()` finds a completed block's phase with one regex pass over the whole history file — no need to re-derive per-entry boundaries the way `_count_top_level_headings`'s fence-awareness does for a different problem (telling two `## ` headings apart).
- **Documented in three places, matching precedent** ("here, in the bundled template, and in Azymetrix" — same pattern as the `.sandglass/` ownership fix): this repo's `CLAUDE.md` *and* `sandglass/templates/CLAUDE.md` (an exact mirror, block-writing section included) both got the `phase:` bullet; `README.md` and `master_plan/user_manual.md` got the CLI-level version for projects that don't read this repo's own `CLAUDE.md`.
- Status badge reuses `run_report.effective_reason()` — caught before shipping that it returns the *specific* stop reason (`quota`, `error`, ...) for a stopped run, not the generic `STATUS_STOPPED`, so the color map keys on every `REASON_*` constant, not the status one.

### 3. Next Steps (For the next agent)
- Not yet exercised against a real multi-hour `sandglass execute` run — only unit tests and one manual smoke test (fixture data, `--no-open`). Worth watching the first real run for whether the 8s refresh is intrusive or right, and whether phase names drift (case-sensitive, exact-match only — `Phase 1` and `phase 1` count as different phases, called out in the docs but not enforced in code).
- Left version at 0.10.0 / CHANGELOG `[Unreleased]` rather than cutting a release — this project's own convention (seen at 0.9.0→0.10.0) is to batch several changes before bumping, and nothing forced an immediate release this time.

## 2026-08-14 - Claude (Sonnet 5) - Hero hourglass animation on the dashboard, using the real brand logo

### 1. Context Snapshot
- **Goal**: A "hypnotizing and mesmerizing," centered hourglass animation on `sandglass dashboard`, per the user's ask right after they dropped a logo file (`sandglass-cli/sandglass logo.jfif`) into the repo.
- **State**: `sandglass-cli/sandglass/dashboard.py` (`_icon_data_uri`, `.hero`/`.medallion` markup+CSS); new `sandglass-cli/sandglass/assets/` (`hourglass_icon.jpg`, `logo_full.jfif`); `setup.py`/`MANIFEST.in` (package the new asset); `tests/test_dashboard.py`.
- **Previous Blocker**: none — direct continuation of the same session's dashboard work.

### 2. Work Done
- **Used the real logo instead of hand-rolling an SVG hourglass.** The supplied artwork has soft organic curves and gradient sand, not geometric triangles — cropping/animating a from-scratch CSS shape risked looking like a crude knockoff next to it. Cropped the icon out of the full logo (excluding the wordmark), saved as `assets/hourglass_icon.jpg` (~10KB, JPEG beats PNG badly here since it's gradient-heavy photographic-ish content, not flat color) and kept the full original at `assets/logo_full.jfif` as source. Verified the crop bounds and the final composed page by actually rendering it headlessly (`chrome.exe --headless=new --screenshot`) rather than trusting the HTML source alone — caught nothing wrong, but this is the first dashboard change actually rendered and eyeballed rather than just read as markup.
- **Animation is glow/motion around the static image, not motion baked into the artwork**: a spinning blurred conic-gradient halo (`14s linear infinite`), a breathing radial-gradient glow (`4s ease-in-out`), and a slow pendulum sway on the whole medallion (`6s ease-in-out`) — three simple, well-supported CSS properties (`transform`, `opacity`, `filter: blur`) layered together read as far more "alive" than the sum of their parts, and none of them risk misaligning with the image content the way overlaying fake falling-sand particles on top of the real artwork would have.
- **Icon embedded as a base64 data: URI baked in at generation time**, not a linked file — the dashboard has to stay a single self-contained HTML file (that's the whole point of it being static/served-nowhere), so `write()` couldn't just point `<img src>` at a sibling path. Cached via `functools.lru_cache` since a long `execute` run regenerates the page after every block and it's the same ~10KB file every time.
- **A missing/corrupt icon degrades to no hero section, not a broken page** — `_icon_data_uri()` catches `OSError` and returns `None`; `generate()` skips the whole `<section class="hero">` block rather than emitting a broken `<img>`. Matters because, unlike the auto-regenerate hook (already inside `execution_engine`'s broad try/except), the plain `sandglass dashboard` CLI command has no such safety net of its own.
- Packaged the new `assets/*.jpg` in both `setup.py`'s `package_data` and `MANIFEST.in` — the editable pipx install used for dev doesn't need this (it reads straight off the source tree), but a real `pip install` elsewhere would silently ship a dashboard with no hero without it. Also caught and fixed `setup.py`'s `version="0.9.0"`, stale since the `__init__.py` bump to `0.10.0` a few commits back — two sources of truth for the same version number, now back in sync.
- Deleted the loose `sandglass-cli/sandglass logo.jfif` (space in the filename, sitting at the package root) after confirming its checksum matched the copy now at `assets/logo_full.jfif` — same asset, one clean location.
- **Found and repaired real corruption in this file, caused by an earlier edit this same session.** Inserting the `CLINE: STOP` entry above dropped the ntfy entry's own `## ` heading line, silently merging its body into the entry above (invisible in a normal read — the content was all still there, just missing its own boundary). Compounded by inserting every new entry at the *top* of the file all session instead of appending at the bottom, which is this file's actual convention — `project_docs.rotate_log`/`tail_entries`/`build_brief` all read `entries[-keep:]`, i.e. newest-last. That inversion is why `sandglass rotate-logs`, run immediately after, archived the four newest real entries (this one, dashboard+phase, CLINE:STOP+the-glued-ntfy-body, and the oldest 08-12 entry) while keeping older 08-13/08-14 entries live — it trusted file order to mean chronological order, which by then it no longer did. Rebuilt both this file and `master_plan/archive/work_log_archive_2026-08-15.md` by hand into true oldest-top/newest-bottom order, heading restored.

### 3. Next Steps (For the next agent)
- Static-frame verified only (headless screenshot). The three infinite CSS animations were checked for syntax validity and standard-property support, not frame-to-frame motion in a live browser — worth a real visual look the first time someone actually watches it for more than a screenshot's worth of time.
- If `setup.py`'s version ever drifts from `__init__.py`'s again, that's the second time — might be worth having one read from the other instead of hand-syncing two literals.
- **Append new entries at the bottom of this file, not the top.** This session got it backwards four times in a row before the mistake was caught. `project_docs.split_entries`/`_ENTRY_RE` also has no fence-awareness (unlike `prompt_source._count_top_level_headings`, which was built specifically to avoid this class of bug) — a future entry that quotes a `## `-prefixed line inside a fenced code block would silently split there too. Worth hardening if it's touched again, but wasn't the cause this time.

## 2026-08-20 - Claude (Opus 5) - AGENTS.md mirror, cold-start window, account enable/disable

### 1. Context Snapshot
- **Goal**: groundwork for running queue blocks on a Grok *subscription* (not the metered xAI API), after Anthropic halved the weekly limit this week — three pooled accounts no longer carry a month.
- **State**: new `AGENTS.md` + `prompt_tools/context.md`; `accounts.py` (`enabled`, `set_enabled`), `cli.py` (`accounts --enable/--disable`, `_lint_agent_mirror`), `dashboard.py` (`_accounts_card`), `project_scaffold.py`, both `CLAUDE.md` copies, README/user_manual/CHANGELOG.
- **Previous Blocker**: none.

### 2. Work Done
- **The constraint that shaped everything: a non-Claude block cannot join the warm session.** It runs a different binary, so `--resume` doesn't apply — it starts cold, and it reads `AGENTS.md`, not `CLAUDE.md` (verified: Claude Code does *not* read `AGENTS.md`; the "reads it as a fallback" claim in several guides is wrong).
- **Chose a byte-identical copy over a symlink or an `@import`.** Git-on-Windows checks symlinks out as plain text unless every clone sets `core.symlinks`, and a silently gutted `CLAUDE.md` is worse than drift. Made the sync rule mechanical instead of aspirational — `queue lint` diffs the pair (line endings normalised) and warns, which is the moment a non-Claude block is about to read the stale one.
- **`context.md` is capped and rewritten, never appended** — 5 entries / 120 lines, newest-**first**, deliberately the opposite of this file. Said so in the file itself, because that exact ordering confusion is what made `rotate-logs` archive the four newest entries on 08-14.
- **`enabled` persists in `accounts.json`, not in `accounts_state.json`.** Exhaustion expires on a clock; a standing "skip this one" must not. Follow-ons that were not obvious: `earliest_reset()` must exclude disabled accounts (otherwise the engine wakes for one it may not touch), `load()` must reject an all-disabled file, and `set_enabled` must refuse the last enabled account — `advance()` returning None with no reset time is a forever-wait with nothing on screen to explain it.
- Dashboard Accounts panel is names-and-states only: `.sandglass/` is inside the tree, readable by any block under `bypassPermissions`.

### 3. Next Steps (For the next agent)
- **The executor is not built — a Grok block still cannot run.** Open decision: a second client shelling out to `opencode run` (needs its own stream parsing; loses `--resume`, `--effort`, `--max-budget-usd`) versus an Anthropic-wire→xAI-OAuth proxy. Recommend the former; the proxy means maintaining an auth shim against a client-bound endpoint that is not a public contract.
- **Verify before building**: whether a standard SuperGrok tier can actually reach the OAuth inference endpoint — there are reports of 403s enforcing Heavy-only despite the docs. If that holds, the whole approach is dead and the answer is the metered xAI API instead.
- `master_plan/SYSTEM_MAP.md` is **empty (0 bytes)**, though `CLAUDE.md` names it the first thing to read before grepping the tree.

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
