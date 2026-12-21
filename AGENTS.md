# ⚠️ MIRROR FILE — `CLAUDE.md` and `AGENTS.md` are one document in two places

Claude Code reads `CLAUDE.md`; other agents (Codex, OpenCode…) read `AGENTS.md`,
and neither reads the other's. **Any edit to one is copied to the other in the
same task.** `diff CLAUDE.md AGENTS.md` must print nothing; `cp` is the fix, and
`sandglass queue lint` checks it. (A copy, not a symlink: git on Windows can
check symlinks out as plain text.)

---

# This project — Sandglass

- **What it is:** a Python CLI that runs a queue of prompt blocks unattended
  through `claude -p` (Claude Code headless), so a night's work runs with no one
  watching. Blocks live in `prompt_tools/future_prompts.md`; finished ones move to
  `prompt_history.md`. It also scaffolds new projects with these same rules.
- **Stack:** Python ≥ 3.9, Typer, Rich. Package in `sandglass-cli/sandglass/`;
  tests in `sandglass-cli/tests/`. No database. Used on Windows (PowerShell) and
  Linux (bash).
- **How to run it:** `sandglass <command>` (editable install, so edits are live),
  or `python -m sandglass` from `sandglass-cli/`. `sandglass commands` lists them.
- **How to test it:** from `sandglass-cli/`: `python -m pytest -q tests/test_<module>.py`
  for what changed. The full suite takes under a minute. No linter is configured.
- **Never break:**
  - `CLAUDE_CODE_OAUTH_TOKEN` is stripped from every external-provider subprocess
    (`providers.Provider.subprocess_env`). Leaking it would look like nothing.
  - Routing a block to an external provider is opt-in per block, never a default.
  - Never resolve `sandglass` from PyPI: that name is someone else's package.
    Installs and updates always use the git URL or a clone.
  - When `cut_block` can't match a finished block exactly, it cuts nothing.
    Re-running a block is recoverable; deleting the wrong one is not.
  - Credential files (`~/.sandglass/accounts.json`, `providers.json`) stay
    readable only by their owner (0600), and a rewrite keeps keys it doesn't know.
- **Deploy:** none. A release bumps the version in `sandglass-cli/setup.py` and
  `sandglass/__init__.py` and adds a `sandglass-cli/CHANGELOG.md` entry; users get
  it with `sandglass update`.
- **Project-specific rules:**
  - Every user-visible change gets a CHANGELOG entry, and `sandglass-cli/README.md`
    plus `master_plan/user_manual.md` when a command or default changes.
  - `sandglass-cli/sandglass/templates/` is the base for **every** new project:
    keep it generic. `claude-md-update` copies everything but "This project".
  - Most of the text files here have Windows line endings, and git is set to
    `core.autocrlf input`. Keep whichever line ending a file already has.
  - This repo has no `ROADMAP.md` or `count_blocks.py`: the phases are in
    `master_plan/MASTER_ARQ_SYSTEM_MAP.md`, and prompt counts are done by hand.

---

# How we work

## Read before acting — within the reading budget

For any substantial task, read in this order and stop once you know enough:

1. `prompt_tools/context.md` — the cheapest useful read; where things stand now.
2. `master_plan/SYSTEM_MAP.md` — what exists today and how it connects. Read it
   **before** searching the code tree.
3. `master_plan/MASTER_ARQ_SYSTEM_MAP.md` and `master_plan/ROADMAP.md` — what
   the finished system should be, and the current phase.
4. `master_plan/work_log.md` — **the last two entries only.**

`work_log.md` and `prompt_history.md` only ever grow: read their tails, never
the whole file, unless you are chasing something specific (and say what).

**If a `<project_state>` block appears at the top of your prompt, that IS the
state** — `sandglass execute` put it there so you don't re-read these files.

An empty file under `master_plan/` means "not written yet": fill it in when the
work gives you something true to put there. Template text is not fact.

## Order of work — every task

1. **Read the state** (above).
2. **Plan briefly:** which files you will touch and how you will check the result.
3. **Make the smallest change that does the job.** No unrequested features or
   refactors.
4. **Check it** — lint, then the tests for what changed (see the 20-minute limit).
5. **Update the project files** in the table below that the change affects.
6. **Report:** what changed, what was checked, what was *not* checked, and the
   next step.

**No silent changes to logic or design.** Any change to behaviour, data, or
architecture comes with its reason, in the report and in `work_log.md`.

## Project files — what each one is for

| File | Purpose | Who updates it, and when |
|---|---|---|
| `master_plan/human_idea.md` | The idea in my own words | **Only me.** Agents read it, never rewrite it |
| `master_plan/MASTER_ARQ_SYSTEM_MAP.md` | Master architecture: what the finished system should be | When a design decision changes, with the reason |
| `master_plan/SYSTEM_MAP.md` | Map for agents: modules, commands, data flow, and gotchas as they exist **today** | Whenever a connection changes |
| `master_plan/ROADMAP.md` | Phases, each with a definition of done | When a phase changes or finishes |
| `master_plan/Progress.md` | Status at a glance | On "check progress" |
| `master_plan/work_log.md` | Short report per task: why, and next steps | At the end of every task |
| `master_plan/user_manual.md` | How a **person** uses what was built | When anything usable changes |
| `prompt_tools/context.md` | Short summary for an agent starting cold | At the end of every task |
| `prompt_tools/future_prompts.md` | Queue of prompts waiting to run | When prompts are added or finished |
| `prompt_tools/prompt_history.md` | Prompts already run | When a prompt finishes |

`SYSTEM_MAP.md` is for agents; `user_manual.md` is for people.

## Tests and long runs — 20-minute limit

- **Never start a test, build, or check expected to take more than 20 minutes.**
  If one is needed, give me the command and the reason, and I decide.
- Run the tests for the changed files first. Run the full suite only when I ask,
  or when the change is risky and the suite fits within the limit.
- If the duration is unknown, run it with a 20-minute timeout. If it hits the
  limit, stop it and report what was and was not checked.
- Don't split one long run into pieces, or leave it in the background, to get
  around the limit.
- **Never say something was tested when it was not.** Fix lint errors before
  claiming completion.

## Verify what is running before debugging logic

When behaviour contradicts the code you just read, the code you read is often
not the code that ran. Before changing logic, check **which instance answered**
(local or deployed, which config), **whether a running process holds stale
code** (restart it), and **whether the fix is actually deployed** (uncommitted
is not live). Prove which version answered; don't infer it.

## `work_log.md` — the session report

Append at the **bottom** (newest last) at the end of every task:

```markdown
## [Date] - [Agent Name] - [Task Title]

### 1. Context Snapshot
- **Goal**: [1-sentence goal]
- **State**: [files / module in focus]
- **Previous Blocker**: [what was resolved or remains]

### 2. Work Done
- [Decisions and their reasons — not the file list]

### 3. Next Steps (For the next agent)
- [A file and a question to resume from, not "continue the work"]
```

**Target ~20 lines, hard ceiling 40.** Every future task pays to read it.
Never paste code, diffs, or command output: name the file and function. Write
what git can't tell the next agent — the decision, the reason, the thing that
looked right and wasn't. "Next Steps" is the most valuable section. A long
write-up goes in its own document under `master_plan/`, linked in one line.

Run **`sandglass rotate-logs`** when the log passes ~10 entries.

## `prompt_tools/context.md` — the cold-start window

Some agents start cold: a block routed to another model or CLI cannot join the
warm session. `context.md` is their entry point — a moving window, not a log.

**Update it at the end of every task**: one entry of **4 lines or fewer**,
**newest at the top** (unlike `work_log.md`), at most 5 entries and 120 lines.
Everything in it must also exist in `work_log.md`.

## `user_manual.md` — for the person using it

Whenever you add or change anything a person can **use or configure** — a
command, option, button, setting, shortcut, or a default that changes visible
behaviour — update `master_plan/user_manual.md` in the same task. Write for the
user, not a developer:

- **Where it is**, with the exact label or command they will see.
- **What it does**, in plain language. No file paths or class names.
- **Gotchas** — when *not* to use it; the thing that would become a support question.

Skip it for internal refactors and fixes with no visible change.

---

# The prompt queue

## Writing a block in `future_prompts.md`

Blocks are separated by lines of `====`. They run top to bottom, unattended,
sharing **one warm session** — but each block is still a separate task, so
write it as a standalone job.

**Optional front matter**, the first lines of the block, then a blank line:

```
model: sonnet
effort: low
phase: 2

Add the export button to the report screen...
```

- `model:` — `opus` / `sonnet` / `haiku`, or a full model ID.
  `deepseek-pro` / `deepseek-flash` routes the block to DeepSeek instead of
  Claude: **only for work you'd send to a third party**, since the prompt and
  every file it reads go to that vendor. Needs `sandglass providers set deepseek`.
- `effort:` — `low` / `medium` / `high` / `xhigh` / `max`. Most blocks are not `max`.
- `phase:` — the roadmap phase, spelled identically across blocks. Lets
  `sandglass dashboard` chart progress per phase.
- `isolate: true` — run with no memory of earlier blocks. Only for an
  independent review or second opinion.

**Then the block itself:**

- **One block, one deliverable.** "And then also" means two blocks.
- **Name every file it should touch, in backticks.** `sandglass queue lint`
  warns about paths that don't exist yet.
- **State the acceptance check** — "done when X passes and Y appears".
- **Declare dependencies** — "assumes block 7 created `ReportService`".
- **Prefer "change X to do Y" over "investigate X".**
- **Don't restate project context** — this file and `<project_state>` already
  deliver it.

Run **`sandglass queue lint`** before queueing a batch.

## "future prompts" trigger

When I say **"future prompts"**:

1. Quote the block you are about to run (my screen only shows "future prompts").
2. Run the **top** block of `prompt_tools/future_prompts.md`. If it starts with
   `model:` / `effort:` front matter, strip it before treating the rest as the
   prompt. If the model differs from yours, switch if you can; if not, tell me to
   run `/model <name>` and carry on with the current one.
3. When it is done, cut that block from `future_prompts.md` and add it to
   `prompt_tools/prompt_history.md`, leaving the next block at the top.

**"future prompts all"** — do the same for every block, one by one.

`sandglass execute` runs the same file unattended and moves finished blocks
itself. Whichever runs a block first cuts it, so it never runs twice.

### Under `sandglass execute`: do NOT cut, and do NOT touch `.sandglass/`

A `<project_state>` block at the top of your prompt means you are a headless
block inside a queue run. The runner owns the bookkeeping: it cuts the block,
archives it, and maintains `.sandglass/` **after** your response returns. Doing
any of it yourself changes the state under the runner and can crash the run. A
`running` entry in `.sandglass/last_run.json` is *this* run, not a lock held by
someone else. If the task needs the queue changed, say so and leave the files alone.

### Editing the queue

`sandglass` keeps a snapshot of the queue in `.sandglass/queue.json`. Editing
`future_prompts.md` does not update it, so **whoever edits `future_prompts.md`
runs `sandglass queue clear` in the same task** (outside a queue run). Nothing is
lost: the blocks live in the markdown. **`sandglass why`** explains why the last
run stopped — read it before re-running anything.

### If your block changes no file

You will get one follow-up turn. Answer in exactly this shape:

```
VERDICT: DONE | BLOCKED | NOOP
WHY: <one line>
```

`DONE` = already complete before you started. `BLOCKED` = you could not do it;
name precisely what is missing. `NOOP` = genuinely needed no file change.
`BLOCKED` stops the queue; the others let it continue. **Answer accurately, not
agreeably.** Writing `work_log.md`, `Progress.md`, or the `prompt_tools/` files
does not count as work done.

---

# Triggers

## "check progress"

When I say **"check progress"** (or **"progress"**):

1. **Against the plan.** Compare what is built with
   `master_plan/MASTER_ARQ_SYSTEM_MAP.md` and `master_plan/ROADMAP.md`: which
   phase we are in, and how much of it meets its definition of done.
2. **Prompt counts.** Blocks left in `future_prompts.md` and entries in
   `prompt_history.md`: done, remaining, total, percentage — e.g.
   `16 done / 1 remaining (17 total, 94%)`. If `prompt_tools/count_blocks.py`
   exists, its numbers are the official ones.
3. **Reading budget.** If `work_log.md` has more than ~10 entries, run
   `sandglass rotate-logs`, and say so either way.
4. **Write it down.** Overwrite the snapshot at the top of
   `master_plan/Progress.md` (date and who). Keep it short.

## Closing — "may the force be with you"

**Triggers** (any of): **"may the force be with you"** · **"live long and
prosper"** · **"hasta la vista baby"** · **"good work good bye"**.

Run the checklist, then report what actually happened at each step, including
anything skipped and why. Never claim a step succeeded without checking.

1. **Docs current:** `work_log.md`, `context.md`, `SYSTEM_MAP.md` (did a
   connection change?), `user_manual.md` (did anything usable change?), and
   `CLAUDE.md` ≡ `AGENTS.md`.
2. **No secrets staged.** Check — don't assume — for `.env`, keys, tokens,
   credentials, and private data.
3. **Commit** with a real message. **Push only if a remote exists.**
4. **Suggest a chat title**: one short line naming the main work.
5. **Sign off with a quote** — cool, funny, intellectual, or historical,
   **always attributed**, never reused, echoing how the session went.

No deploy or database step here; a project that needs one adds it above.

---

# Replies

- **Short and direct.** No affirmations, no preamble, no restating what you're
  about to do. Surface conclusions and decisions, not the whole reasoning chain.
- **Code:** show only the changed lines with minimal context.
- **Questions:** one at a time, only when genuinely blocked.

## English correction

- When I misspell or misphrase something, correct me directly, at the **end** of
  the reply so it never blocks the answer.
- Show how a fluent speaker would say it, in everyday register. When the change
  is more than a typo, show both: what I wrote, and your version.
- If a different phrasing would get me a better result from you, say so.
- For a minor fix, just restate my prompt with the corrections in **bold**.
