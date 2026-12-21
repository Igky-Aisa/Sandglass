# Sandglass CLI — User Manual

A plain-language guide to installing and using Sandglass day-to-day. For the
technical architecture, see `MASTER_ARQ_SYSTEM_MAP.md`; for the original idea,
see `human_idea.md`; for a terser command reference, see
`sandglass-cli/README.md`.

---

## 1. What Sandglass is for

You have a Claude Pro or Max subscription. It gives you a **rolling usage
quota** that refreshes on a schedule — it is not a pay-per-token bill. If you
have a stack of prompts to run (a multi-step build, a batch of refactors, a
pile of one-off questions), running them one at a time and babysitting each
one wastes the plan you're already paying for.

Sandglass lets you:

1. Queue up prompts (as raw text or from files) ahead of time.
2. Walk away.
3. Run `sandglass execute` and let them run sequentially — and if a prompt
   hits your subscription's usage limit partway through, Sandglass waits
   for it to refresh and keeps going on its own, instead of just stopping.
4. Come back to saved responses, a history log, and a queue that only ever
   contains the prompts that *haven't* run yet.

This last point is the actual point of the tool: without auto-resuming past
a quota hit, running a queue is no better than pasting the same prompt into
a chat window yourself and waiting. §6 covers exactly how this works.

**Important:** Sandglass runs prompts through the `claude` command-line tool
itself, in headless mode — it does **not** use a separate Anthropic API key
and does **not** bill pay-per-token API credits. It uses whatever account
`claude` is already logged into. If that's your Pro/Max subscription, that's
what gets used.

---

## 2. First-time setup

You need two things installed before Sandglass is useful:

1. **Claude Code** (the `claude` command). If you don't have it yet:
   https://claude.com/claude-code
2. **Sandglass itself**, from this repo:

   ```bash
   cd sandglass-cli
   pip install -e .
   ```

   On a machine where you just want to *use* it rather than work on it, pipx
   keeps it isolated and puts `sandglass` on your PATH:

   ```bash
   pipx install "git+https://github.com/Igky-Aisa/Sandglass.git#subdirectory=sandglass-cli"
   ```

**On Linux (Ubuntu/Debian)**, use any terminal with the normal bash shell. The
commands are the same as in PowerShell; only the install differs, because the
system blocks a plain `pip install`:

```bash
# Claude Code (puts `claude` in ~/.local/bin)
curl -fsSL https://claude.ai/install.sh | bash

# Sandglass, in its own environment, run from inside the cloned repo
python3 -m venv ~/.local/share/sandglass/venv
~/.local/share/sandglass/venv/bin/pip install -e ./sandglass-cli
mkdir -p ~/.local/bin
ln -s ~/.local/share/sandglass/venv/bin/sandglass ~/.local/bin/sandglass

# Only if ~/.local/bin isn't on your PATH yet
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc && source ~/.bashrc
```

**Moving from another computer:** your pooled accounts and provider keys don't
travel with the project. They live in `.sandglass` in your home folder
(`accounts.json`, `providers.json`). Copy those two files over yourself, then run
`chmod 600 ~/.sandglass/*.json` so only you can read them. Without them,
Sandglass uses whichever account `claude` is logged into.

> ⚠️ **Never `pip install sandglass` on its own.** That name belongs to a
> different, unrelated project on PyPI — you'd install someone else's package
> instead of this one. Always give the full git URL, or install from a clone.

### Keeping it up to date

```bash
sandglass update --check    # show what would change, change nothing
sandglass update            # do it
```

It figures out how Sandglass got onto the machine and does the right thing.
If you installed from a **clone**, it runs `git pull` — the code is live
straight away, nothing gets reinstalled. If you installed a **copy** (the pipx
one-liner above), it reinstalls from GitHub.

**Gotcha:** if you have your own uncommitted edits in the Sandglass source, it
will refuse and tell you to commit or stash first. That's deliberate — pulling
over half-finished work is how people lose an afternoon. `--force` skips the
check but still never throws anything away.

**Gotcha:** `sandglass version` only changes on a release, so it's a poor way
to tell whether you have a particular fix. Check for the command instead:
`sandglass commands | grep rotate-logs`.

Then make sure `claude` is logged into your subscription:

```bash
claude auth login
```

You can check this worked at any time with:

```bash
claude auth status
```

which prints something like:

```json
{
  "loggedIn": true,
  "authMethod": "claude.ai",
  "subscriptionType": "pro"
}
```

`"authMethod": "claude.ai"` is what you want to see — it means usage is going
against your subscription, not a separate API bill.

That's it. There is nothing else to configure. Sandglass stores all of its
own data in a `.sandglass/` folder that it creates automatically in
whatever directory you run it from.

---

## 3. Everyday workflow

### Step 1 — Build a queue

Add prompts one at a time, either as text or from a file:

```bash
sandglass queue add "Refactor the auth module to use the new token format"
sandglass queue add --file prompts/write-tests.txt
sandglass queue add "Update the README with the new install steps"
```

Each one gets appended to the queue with a sequential ID (`001`, `002`, `003`,
...) and a title derived from its first line.

**Or skip this step entirely** and just write prompts directly into
`prompt_tools/future_prompts.md` instead — `sandglass execute` picks them
up automatically when nothing's been added via `queue add`. See §5.

Check what's queued at any time:

```bash
sandglass queue list
```

If you change your mind about one:

```bash
sandglass queue remove 2        # 1-based index, matches `queue list`
sandglass queue clear           # asks for confirmation first
sandglass queue clear --yes     # skip the confirmation
```

Before committing to a run, get a rough sense of size:

```bash
sandglass queue stats
```

### Step 2 — Preview before spending anything

```bash
sandglass execute --dry-run
```

This lists every prompt that *would* run, with a rough token estimate and the
model and effort each will use, and sends nothing. Use it to sanity-check a
queue before walking away from it.

Worth pairing with:

```bash
sandglass queue lint
```

This looks for problems that would waste a whole run: a block referring to a
file that doesn't exist yet, an empty block, a misspelled effort level. It
costs nothing — no model is called — and it leaves the queue exactly as it
found it.

**Read the warnings, don't obey them blindly.** A "references X, which does not
exist" warning is often fine: the block might be the thing that *creates* X. It
matters when the block expects something an *earlier* block was supposed to
have built — that's the case where the run burns quota and produces nothing.

### Step 3 — Run it

```bash
sandglass execute
```

Before anything runs, Sandglass tells you which account and plan it's about
to use:

```
Using you@example.com — pro plan (subscription quota).
```

Then it works through the queue one prompt at a time:

```
[1/3] Refactor the auth module to use the new token format
  📤 Sending to Claude (claude-opus-4-8)...
  ✅ Done (8,234 tokens, 1.2 min)
[2/3] Write integration tests
  ...
```

Each completed prompt is:
- removed from the queue immediately (so a later crash or interruption never
  re-runs or loses work),
- saved to `.sandglass/responses/response_<id>.json`,
- archived into `.sandglass/history.json`.

If a prompt hits your subscription's usage limit, `sandglass execute`
doesn't just stop — it waits and retries on its own. See §6 for exactly how.

When everything finishes (or the run stops early for a non-quota reason —
see §8), you get a summary:

```
Queue Complete!
  ✅ 3 prompt(s) executed
  💰 Total tokens: 15,900
  ⏱️ 2.4 minutes
  📁 Responses saved to .sandglass/responses
```

### Step 4 — Look back at what ran

```bash
sandglass history                    # everything completed, ever
sandglass responses list             # every saved response file
sandglass responses show 2           # read one specific response in full
```

---

## 4. Assigning a model per prompt

Different prompts often need different models — a quick "read a config
file" prompt doesn't need Opus, but "redesign this module" might. Every
queued prompt can be pinned to its own model, two ways:

**At add time**, with `--model`:

```bash
sandglass queue add "Refactor the auth module" --model opus
sandglass queue add "Write a one-line changelog entry" --model haiku
```

**Or as a header on the prompt itself** — a `model: <name>` line, then a
blank line, then the prompt. This works whether the prompt comes from
`--file` or as typed text, so it's the natural fit if you're writing prompts
out in a file ahead of time:

```
model: sonnet

Write integration tests for the auth module.
```

If both are present, `--model` wins. Accepted values are the same short
aliases `claude --model` already understands (`opus`, `sonnet`, `haiku`) or
a full model ID (e.g. `claude-opus-4-8`). A prompt with no model set falls
back to the CLI's default. `sandglass queue list` and
`sandglass execute --dry-run` both show which model each queued prompt
will use, so you can double-check a mixed-model queue before running it.

### Effort — how hard the model should think

Alongside the model, each prompt can set an **effort** level: `low`,
`medium`, `high`, `xhigh` or `max`. Lower effort means the model makes fewer
and more consolidated tool calls, writes less preamble, and finishes sooner.
It's the cheapest dial you have that doesn't change which model runs.

```bash
sandglass queue add "Rename the button label" --effort low
```

```
model: sonnet
effort: low

Write integration tests for the auth module.
```

`sandglass execute --effort medium` sets a default for prompts that don't
name their own.

**Rule of thumb:** most blocks are not `max`. Mechanical edits are `low`,
ordinary feature work is `medium`, genuinely hard design work is `high` or
above. If a prompt comes back shallow, raise the effort rather than adding
"think carefully" to the text.

### TIER markers

If your queue file already labels blocks with a marker like
`**TIER: SONNET**` or `**TIER: CHEAP — EXTERNAL-OK**`, Sandglass now reads
those and picks a matching model and effort — `SONNET` → sonnet/medium,
`CHEAP` → haiku/low, `OPUS` → opus/high. Previously the marker was just text
and every block ran on the default model no matter what it said.

**Gotcha:** the marker only counts near the top of a block, and an explicit
`model:`/`effort:` header always beats it. If you'd rather Sandglass ignored
markers entirely, run `sandglass execute --no-tiers`.

### Tagging a block with its phase

If a project's plan is broken into stages (an MVP phase, a polish phase, and
so on), a block can say which one it belongs to with a `phase:` header — same
place as `model:`/`effort:`:

```
phase: Phase 2 - Polish
model: sonnet

Add a dark mode toggle.
```

It doesn't change anything about how the block runs — it exists purely so
`sandglass dashboard` (§13) can chart done/remaining **per phase**, not just
one overall number. Spell it the same way on every block in the same stage
(`Phase 2 - Polish` and `phase 2 - polish` count as different phases). A
project with no notion of phases can skip this entirely — the dashboard just
shows the overall total.

### Running a block on DeepSeek instead of Claude

Some blocks are pure mechanics — a rename across forty files, a batch of
docstrings — and there's no reason for them to eat subscription quota you're
saving for the hard work. Those can run on DeepSeek instead.

**Setup, once per machine:**

```
sandglass providers set deepseek
```

It asks for your DeepSeek API key and hides it as you type. `sandglass
providers list` shows what's configured.

**Then say so in the block** — just name the model at the very top, followed by
a blank line, the same way you'd write `model: opus`:

```
model: deepseek-pro

Rename every foo_bar to fooBar across the models folder.
```

`deepseek-pro` is the strong model, `deepseek-flash` the cheap fast one. If you
prefer, `**CLINE: pro**` as a marker near the top does exactly the same thing.
Everything else works as normal: same file edits, same "did it actually change
anything" check, same cut into `prompt_history.md` when it finishes.

Only names starting with `deepseek-` send a block away. `model: opus` and
`model: sonnet` stay on Claude, as always.

**When NOT to use it.** The block's text, the project brief Sandglass injects,
and every file the block reads all get sent to DeepSeek — not Anthropic, and
under DeepSeek's own data policy. Fine for a rename in your own repo; think
twice for anything you wouldn't paste into a stranger's website.

**Keeping a block on Claude, permanently, whatever else it says.** Put a
refusal line near the top:

```
**CLINE: STOP** — money path. Never external.
```

`STOP`, `no`, `none`, `off`, `never`, `claude-only`, `anthropic`, `internal`
and `local` all mean the same thing, and that refusal **beats everything else
in the block** — a `provider: deepseek` header, a `model: deepseek-pro` line,
another `CLINE:` marker further up. It also counts wherever it appears, not
only in the first few lines, and it is re-checked when the run starts, so a
block already sitting in the queue can't be sent out by an older reading of it.
Write it on anything that touches money, credentials, or a live system.

**Three more gotchas:**

- `**TIER: CHEAP — EXTERNAL-OK**` on your older blocks does **not** send them
  to DeepSeek. That marker means "this would be OK externally"; `CLINE:` means
  "actually do it". Old blocks keep running on Claude.
- **The cost figure for these blocks is a guess.** Sandglass can only price a
  run using Anthropic's rates, so what it prints for a DeepSeek block is a
  rough stand-in — your real bill is on DeepSeek's dashboard. The run summary
  says which blocks those were.
- **A marker Sandglass doesn't recognise does nothing at all.** `CLINE: prox`
  (a typo) leaves the block on Claude and prints a warning — it is never
  treated as "some model name I haven't heard of, send it anyway". Only a
  recognised tier (`pro`, `flash`), a DeepSeek model id, or the vendor's name
  routes a block.
- **Forgot the key?** The block runs on Claude anyway, with a warning, and
  Sandglass quietly swaps `deepseek-pro` for the normal model — Claude has
  never heard of DeepSeek's models, so leaving the name in place would just
  make the block fail. It never fails the queue, and it never goes external by
  accident: only a block that names DeepSeek ever leaves Anthropic. To force a
  whole run back onto Claude, use `sandglass execute --no-external`.

**If the DeepSeek balance runs out mid-run, the queue keeps going.** DeepSeek
is prepaid, so it doesn't slow you down when the money runs out — it refuses
outright (`API Error: 402 Insufficient Balance`). Waiting for that to fix
itself would waste the whole night, because nothing fixes it except you paying.
So Sandglass moves the block instead, in this order:

1. **To your next DeepSeek key**, if you gave it one (see below).
2. **To Claude**, otherwise — the block runs on subscription quota, and every
   later block marked for DeepSeek goes straight to Claude too, without wasting
   a call to find out it's still empty.
3. **Only if Claude has nothing left either** does the run wait: the hourglass
   appears and it resumes when the first account's quota refreshes. After a
   wait like that it gives DeepSeek one more try, in case you topped it up
   while it slept.

You get a phone notification the moment it happens (if you have notifications
set up), so a top-up mid-run is enough to put the cheap blocks back on DeepSeek.

**Adding a second DeepSeek key:**

```
sandglass providers set deepseek --add
```

Without `--add` the key you type **replaces** the stored one; with it, the new
key is kept after the existing ones and used only once the earlier one runs
dry. `sandglass providers list` shows how many are stored. Two keys on two
separate DeepSeek accounts is the difference between a run that keeps going on
DeepSeek and one that spends the rest of the night on Claude quota.

**Turning DeepSeek off for a while — without losing your key:**

```
sandglass providers park deepseek       # stop sending anything there
sandglass providers enable deepseek     # start again
```

Parked, DeepSeek is skipped by every run from now on: a block that asks for it
runs on Claude instead, and says so as it goes. Your key stays exactly where it
is, so turning it back on is one command — you never have to paste the key
again. Both commands print the provider list straight afterwards, where a
parked vendor reads `○ parked`. In `sandglass ui` this is the **Park / Enable**
button on the External providers row, the same button the accounts have.

**When not to use it:** not for a key that has simply run out of money —
Sandglass already moves past that on its own for the rest of the run, and
topping the account up is what fixes it. Park it when you've decided you don't
want to spend anything there for a while, or when you want a stretch of work
kept on Claude without editing every block. If you only mean *this one run*,
use `sandglass execute --no-external` instead and change nothing permanently.

One thing that surprises people: storing a key with `sandglass providers set`
does **not** un-park a provider. It stores the key and warns you that nothing
will use it yet — sending work outside Anthropic always stays something you
switched on deliberately.

---

## 5. Using future_prompts.md as your default queue

You don't have to run `queue add` for every prompt. If the queue is empty
when you run `sandglass execute`, it automatically loads every
`====`-delimited block out of `prompt_tools/future_prompts.md` — the exact
same file and delimiter convention the manual "future prompts" chat workflow
already uses (see the project's `CLAUDE.md`). A `model: <name>` header (§4)
works here too.

```
====

model: opus

Refactor the auth module to use the new token format.

====

====

Write integration tests for the auth module.

====
```

As each block completes successfully, Sandglass cuts it out of
`future_prompts.md` and archives it into the sibling `prompt_history.md`
(labeled `[Sandglass work]`) — newest first, exactly mirroring what the manual
workflow already does by hand. A block that fails, or is still in progress when a run stops, is left
alone in `future_prompts.md` — nothing is lost.

**These two paths — the interactive chat workflow ("future prompts") and
`sandglass execute` — read the same file, but they're not the same thing.**
Saying "future prompts" to me in chat still means *I* read the top block and
run it myself, interactively, in this conversation. Running
`sandglass execute` means the block runs headlessly through `claude -p`,
unattended, with whatever permission mode is configured. Whichever one
processes a block first cuts it out, so the other won't see it — they don't
double-process the same block, but you should be intentional about which one
you're asking for.

**Prompts added directly via `queue add` always take priority** — the
markdown file is only consulted when the queue is completely empty, so
mixing the two workflows never causes a surprising merge.

To keep a separate queue instead of the shared default — for a different
project, or just to keep things split — point Sandglass at a different
file:

```bash
sandglass queue import path/to/other-queue.md   # persists; overrides the default
sandglass queue source                          # shows the current default
```

`queue import` only changes *which file* gets checked — it doesn't load
anything right away. The next time the queue is empty and you run
`sandglass execute`, that's the file it reads.

---

## 6. Warm sessions and auto-resume

### Your queue doesn't start from scratch at every prompt

Prompts run **one after another, unattended** — that's the whole point of the
tool and it hasn't changed. What changed is that they now run inside **one
warm conversation** instead of a brand-new one each time.

It matters more than it sounds. A fresh Claude session re-reads your
`CLAUDE.md`, re-loads the tool descriptions, and re-opens whatever files the
last prompt already looked at — before it does a single useful thing. On a
real project that's tens of thousands of tokens per prompt, paid over and
over. Chained, your queue pays it once.

You'll see it in the run output: the first prompt says
`Sending to Claude (opus)...` and every one after says
`Sending to Claude (opus, warm session)...`.

**The trade-off, stated plainly:** prompt 6 can see what prompt 5 did. That is
exactly why it's cheaper — but it also means prompt 5's mistakes are visible
to prompt 6. Sandglass tells each new prompt, in one line, that the previous
task is finished and this is a separate job, which handles the ordinary case.

**When you want a prompt kept clean**, put `isolate: true` at the top of the
block:

```
isolate: true

Review the auth changes as if you'd never seen them before.
```

That prompt runs on its own with no prior context, and the chain picks back up
on the next one. Good for a second opinion, or a review that shouldn't see the
reasoning of whoever wrote the code.

**When you want the whole batch kept clean:**

```bash
sandglass execute --session-mode prompt    # every prompt separate, retries still resume
sandglass execute --session-mode isolate   # every prompt fully cold (the old behaviour)
```

The warm session ends by itself when the queue empties, when you run
`sandglass queue clear`, or after 24 hours — so tomorrow's unrelated batch
never gets bolted onto today's conversation.

### What happens when you hit your usage limit

This is the part that makes the tool worth using instead of just typing the
prompt into chat yourself. By default, `sandglass execute`:

1. Runs prompts one at a time, same as always. If the interrupted prompt
   came from a markdown queue source (§5), it's noted as **interrupted** in
   `prompt_history.md` — the block itself is *not* cut out (only a
   successful completion does that), so the eventual retry picks it up
   exactly where it was, and the gap between "started" and "actually
   finished" is visible in the log rather than silent. The retry also
   **rejoins the same warm session**, so it continues from where the
   interrupted prompt got to instead of working the whole thing out again
   from nothing — even if the wait spanned hours and a restart of your
   machine.
2. If a prompt fails because your subscription's usage window is exhausted,
   it doesn't give up — it reads the **exact time Claude Code says the quota
   refreshes**, adds a 2-minute safety buffer (retrying right at the exact
   boundary risks hitting the same limit again before the window has really
   rolled over), and waits until then, showing a small live animated ASCII
   sandglass in your terminal — nine compact lines, sized like a spinner
   rather than a big block, with a live countdown folded right in — so a
   multi-hour wait never looks like it froze. It pours the way a real
   hourglass does: the **top chamber empties from the top down**, thinning
   from `:` to `.` before a row clears; a thin **stream of grains falls**
   through the neck; and the **bottom chamber fills from the base up**, one
   grain at a time, piling into a heap that spreads out from the middle of
   the lowest row. When it has all poured it holds still for a moment, then
   flips and starts over. A full pour takes about ten seconds —
   deliberately unhurried, since what you are waiting on is measured in
   minutes or hours. If output is piped
   or redirected to a file instead of a real terminal, the animation doesn't
   print at all — just the start and resume messages — so it never floods a
   log with thousands of frames.
3. Once that time passes, it automatically retries — and because completed
   prompts are already durably removed from the queue, it just continues
   exactly where it left off, from zero, on the same prompt (nothing partial
   carries over across a quota hit — the prompt is resent in full).
4. Repeats until the queue is empty, or something *other* than a quota limit
   fails (a bad prompt, a network error). Those are never auto-retried — the
   run stops and tells you to look at it, since blindly retrying wouldn't fix
   a broken prompt.

```
✖ Quota limit reached.
Expected to refresh at 2026-07-22T21:15:00+00:00.
Waiting 42.0 min for quota to refresh (expected around 2026-07-22T21:15:00+00:00). Press Ctrl-C to stop (queue stays intact).

╭─────╮
\     /
 \:::/
  \:/
  )*(    41.6 min remaining
  /.\
 /   \
/ ::. \
╰─────╯

⌛ Resuming — retrying the queue now.
```

(That is one frame mid-pour: the top row has emptied, a grain is falling
through the cone, and three have piled up at the bottom — the last one still
loose. The rounded top and bottom lines are the glass itself, so they stay
unbroken; the sand piles up *on* the base, never through it.)

If Claude Code doesn't report an exact refresh time, it falls back to
checking every 15 minutes instead (`--poll-interval` to change that). See
§13 if you'd rather get a push notification than watch the terminal.

### When the connection drops mid-block

Separate from a usage limit, and handled separately. Sometimes a block dies to
the network rather than to anything real — the connection is lost part-way
through a response, the API answers "overloaded", a gateway times out. You'll
have seen it as:

```
Connection lost mid-response. The response above may be incomplete.
```

Nothing is actually wrong: the prompt is fine, your account is fine, your
balance is fine — only the timing was wrong. So Sandglass now **waits 5 minutes
and sends the same block again, up to 3 times**, picking up the conversation
where the drop interrupted it rather than starting the block over from cold.
Only if all three fail does the run stop and tell you.

It stays quiet on your phone while it retries — this is the case that fixes
itself, and a 3am buzz about something already being handled just teaches you to
ignore the notifications that matter. If it gives up, that stop notifies as any
other error does.

To change it:

```bash
sandglass execute --connection-wait 600     # wait 10 minutes instead of 5
sandglass execute --connection-retries 5    # try 5 times instead of 3
sandglass execute --connection-retries 0    # off: a drop stops the run, as before
```

**Note:** this only covers genuine connection faults. A usage limit that happens
to say "please try again later" is still treated as a usage limit — it waits for
the window or switches account (above), rather than retrying three times into
the same wall.

As a safety net: if the *same* prompt fails the *same* way five times in a
row without any progress, Sandglass stops trying and tells you to
investigate — that pattern usually means something other than quota is
actually wrong, and looping on it forever wouldn't help.

**To get the old, non-waiting behavior** (stop at the first failure,
including a quota hit, and don't retry):

```bash
sandglass execute --once
```

Ctrl-C at any point during a wait stops cleanly — the queue is exactly as it
was, nothing is lost.

### Parking an account for the rest of the week

Weekly limits are not nightly ones. When one of your accounts is done for the
week, leaving it in the pool costs you a block on every run — the rotation lands
on it, burns a real request finding out it is still spent, then moves on. Park it
instead:

```bash
sandglass accounts --disable work     # every run skips it from now on
sandglass accounts --enable work      # put it back
```

Both commands print the pool straight afterwards, so you can see the result
without running a second command. A parked account shows as `○ disabled`, and
`sandglass accounts --probe` skips it rather than spending tokens on it.

**It works on a run that is already going.** Sandglass checks the file before
every block, so parking an account while a queue is running moves the next block
off it — you don't have to stop the run. The block in flight finishes on the old
account (switching mid-block would throw that block's work away). If you park
*every* account, the run stops and says so instead of waiting all night for
something that will never change.

**If an account is closed or blocked** — you cancelled it, or the message reads
*"Your organization has disabled Claude subscription access for Claude Code"* —
the run no longer dies on it. It drops that account for the rest of the night,
retries the block on the next account, and tells you at the end which one it
gave up on and how to park it. Your accounts file is never edited for you.

**When not to use it:** not for an account that is merely out of quota *today*.
Sandglass already tracks that on its own and brings the account back the moment
its window refreshes, whereas disabling is a standing decision that nothing but
you will ever undo. Use it for the week-long case, or for an account you want
kept out of a particular stretch of work.

Sandglass will not let you disable your last enabled account: a pool with
nothing in it cannot run anything.

---

## 7. Understanding permission mode

Because queued prompts run unattended, there's no one available to click
"allow" if Claude wants to use a tool (edit a file, run a shell command,
etc.). So **Sandglass defaults `sandglass execute` to
`--permission-mode bypassPermissions`** — every queued prompt gets full tool
access (file writes, shell commands) with no confirmation step at all. This
is the mode the tool is actually designed to run unattended in, so a queued
prompt never stalls or gets silently denied partway through a batch.

Sandglass prints a warning before every run as a reminder of this — **only
queue prompts you actually trust.**

If you'd rather a run respect the same permission rules an interactive
`claude` session in that directory would use, ask for the stricter mode
explicitly:

```bash
sandglass execute --permission-mode default
```

---

## 8. What happens when something goes wrong

Sandglass is built so a bad run never loses your queue:

- **You hit your subscription's usage limit**: covered in §6 — by default
  this auto-resumes on its own, it doesn't just stop.
- **A prompt fails for a non-quota reason** (bad prompt, network error,
  auto-resume gave up after too many stalls): the run stops right there.
  That prompt and everything after it stay in the queue untouched. Fix
  whatever went wrong, then run `sandglass execute` again.
- **The queue file gets corrupted** (rare, e.g. a disk error mid-write): it's
  automatically backed up to a timestamped `.bak` file and replaced with a
  fresh empty one — nothing is silently thrown away without a trace.
- **You press Ctrl-C** (mid-run, or mid-wait during auto-resume): whatever
  was in flight is abandoned, but everything not yet completed stays queued.

---

## 9. Command reference

| Command | What it does |
|---|---|
| `sandglass queue add TEXT` | Queue a prompt from raw text |
| `sandglass queue add --file FILE` | Queue a prompt from a file |
| `sandglass queue add TEXT --model MODEL` | Queue a prompt pinned to a specific model (see §4) |
| `sandglass queue add TEXT --effort LEVEL` | Queue a prompt at a specific thinking depth (see §4) |
| `sandglass queue list` | Show everything currently queued (including per-prompt model and effort) |
| `sandglass queue lint` | Check queued blocks for problems before spending anything (see §3) |
| `sandglass queue remove INDEX` | Remove one prompt (1-based index) |
| `sandglass queue clear [--yes]` | Empty the whole queue |
| `sandglass queue stats` | Queue size + rough token estimate |
| `sandglass queue import FILE` | Set the default queue source (see §5) |
| `sandglass queue source` | Show the current default queue source |
| `sandglass execute` | Run the queue, auto-resuming through quota hits (see §6); falls back to the default queue source (§5) if nothing's queued |
| `sandglass execute --once` | Old behavior: single pass, stop at the first failure |
| `sandglass execute --dry-run` | Preview a run without sending anything |
| `sandglass execute --poll-interval SECONDS` | Fallback retry cadence when no exact reset time is known (default 900 = 15 min) |
| `sandglass execute --permission-mode MODE` | Loosen/tighten unattended tool access (see §7) |
| `sandglass execute --effort LEVEL` | Default thinking depth for prompts that don't set their own (see §4) |
| `sandglass execute --budget-usd N` | Stop any single prompt once it has cost N dollars |
| `sandglass execute --no-brief` | Don't inject the project-state brief; let each block read the full work log (see §12) |
| `sandglass execute --session-mode MODE` | `chain` (default), `prompt`, or `isolate` — how much context blocks share (see §6) |
| `sandglass execute --no-tiers` | Ignore `TIER:` markers in block text (see §4) |
| `sandglass execute --connection-retries N` | Retries after a dropped connection (default 3; 0 = off, see §6) |
| `sandglass execute --connection-wait SECONDS` | Wait before each of those retries (default 300 = 5 min) |
| `sandglass accounts` | List pooled subscriptions and which have quota now (see §6) |
| `sandglass accounts --probe` | Spend one tiny request per account to prove each token still works |
| `sandglass accounts --disable NAME` | Park an account — every run skips it until you re-enable it (see §6) |
| `sandglass accounts --enable NAME` | Put a parked account back into the rotation |
| `sandglass providers list` | Show which external providers have a key, and which are parked (see §4) |
| `sandglass providers set NAME` | Store an API key for an external provider (see §4) |
| `sandglass providers park NAME` | Stop sending work to an external provider, keeping its key (see §4) |
| `sandglass providers enable NAME` | Put a parked provider back into service |
| `sandglass rotate-logs [--keep N]` | Archive old work-log / prompt-history entries (see §12) |
| `sandglass update [--check]` | Update Sandglass itself from its git repo (see §2) |
| `sandglass history` | Show everything ever completed, with tokens and cost |
| `sandglass responses list` | List saved response files |
| `sandglass responses show INDEX` | Read one saved response in full |
| `sandglass dashboard [--no-open]` | Write and open a visual status page (see §13) |
| `sandglass ui [--port N] [--no-open]` | Serve that page with working Run/Stop buttons (see §13) |
| `sandglass sleeptime` | Show the hours when notifications are silenced (see §13) |
| `sandglass sleeptime START END` | Set them, e.g. `sandglass sleeptime 22 6` (default 22:00–06:00) |
| `sandglass sleeptime --off` / `--on` | Silence nothing / restore the saved window |
| `sandglass commands` | List every command with a one-line description |
| `sandglass version` | Print the installed version |
| `sandglass new-claude-project [PATH]` | Scaffold `CLAUDE.md` + `AGENTS.md` + `master_plan/` + `prompt_tools/` into a new project (see §14) |
| `sandglass claude-md-update [SOURCE]` | Adopt `SOURCE` as the template `new-claude-project` will use next (see §14) |

---

## 10. FAQ / troubleshooting

**"sandglass: command not found"**
Run `pip install -e .` from inside `sandglass-cli/`.

**"the 'claude' CLI was not found on PATH"**
Install Claude Code: https://claude.com/claude-code

**"claude is not logged in"**
Run `claude auth login`.

**I'm not sure whether this is using my subscription or billing something
else.**
Run `claude auth status` — you want to see `"authMethod": "claude.ai"`.
`sandglass execute` also prints the account/plan it's about to use every
time, before it sends anything.

**".sandglass/ permission denied"**
Check folder permissions in whatever directory you're running Sandglass
from — it needs to create a `.sandglass/` subfolder there.

**A run stopped partway through — did I lose my queue?**
No. See §8 — anything not yet completed is still in the queue. Just run
`sandglass execute` again.

**What actually kicks off execution — do I need to schedule something, or
does it sit there checking for quota?**
`sandglass execute` is still the only trigger — there's no separate
scheduler or background daemon, and you still need to run the command
yourself once. But once it's running, it **does** sit there and wait out a
quota hit on its own (see §6) — you don't have to notice and manually re-run
it anymore. What's still missing (Phase 2) is something that starts that
first `sandglass execute` for you on a schedule, and running fully
detached without holding a terminal window open.

**Do I still need `queue add` for every prompt?**
No — see §5. Write prompts straight into `prompt_tools/future_prompts.md`
and `sandglass execute` picks them up automatically whenever the queue is
otherwise empty.

**Does `sandglass execute` update `master_plan/work_log.md` itself?**
Not directly — but see §12. Each queued prompt runs as a full headless Claude
session that can (and for substantial changes, does) write its own entry
there on its own initiative. `sandglass execute` backstops that: if a
completed prompt's own run didn't touch `work_log.md`, it appends a short
fallback entry itself, so the log stays complete either way.

**Can I get a phone/desktop notification instead of watching the terminal?**
Yes — see §13. Set `SANDGLASS_NTFY_TOPIC` (env var or `.env` file) and
`sandglass execute` pushes via ntfy.sh when token limits are hit, when it
resumes, and at the end of the batch. Unset by default; nothing is sent until
you configure it. Note that pushes are silenced overnight by default
(22:00–06:00) — `sandglass sleeptime` changes or disables that.

---

## 11. What's not built yet (Phase 2)

- Something to *start* `sandglass execute` on a schedule (auto-resume once
  it's already running is built — see §6; this is about not having to run
  the initial command yourself)
- Background execution — running fully detached, without holding a terminal
  window open
- Adding multiple files to the queue in one command
- Exporting responses to Markdown/CSV

---

## 12. Work log backfill (for projects that keep a work_log.md)

Some projects — this one included — keep a `master_plan/work_log.md`: a running,
append-only log of what was done, session by session, in a specific narrative format
(goal, state, work done, next steps). If that project also has a CLAUDE.md mandating a
log entry after every task, a queued prompt run through `sandglass execute` is a full
headless `claude -p` session that reads that same CLAUDE.md — so it genuinely can, and
often does, write its own proper entry there for anything substantial.

The catch: that's a judgment call the prompt makes for itself, and a small, quick prompt
routinely decides it isn't worth a full report. Rather than leave that gap, `sandglass
execute` backstops it:

1. If `master_plan/` already exists in the directory you're running from, it notes
   `work_log.md`'s modification time and size right before sending the prompt.
2. Right after the prompt completes, it checks again.
3. **Unchanged** → the prompt didn't log itself, so Sandglass appends a short fallback
   entry — the prompt as the goal, a one-line summary of the response (the same kind
   used for the "what has been done" bullets in §3), and a pointer to the full saved
   response in `.sandglass/responses/`.
4. **Changed** → the prompt already wrote something of its own. Sandglass leaves it
   alone — no duplicate, redundant entry gets appended on top of a real one.

This only ever kicks in if `master_plan/` is already there. In a directory that doesn't
use this convention, Sandglass doesn't create it — it's a generic prompt-queue tool, not
something that should impose one project's documentation convention on every project it
runs in.

A fallback entry is clearly labeled as such (`Auto-logged by sandglass execute...`) so
it's never mistaken for a real narrative report someone (or some other headless run)
wrote by hand.

### The work log is also the most expensive file in the project

Every block in a queue runs as its own fresh Claude session. If your CLAUDE.md
tells agents to read `work_log.md` before starting, that read happens **once
per block** — against a file that only ever grows. On a mature project it can
easily be the largest single cost of a run, and it buys almost nothing: what
matters is the last session or two.

Sandglass handles this two ways, and both are on by default:

**A project-state brief is prepended to each prompt.** Before sending a block,
Sandglass builds a short `<project_state>` block from the last two work-log
entries plus `Progress.md`, and tells the run not to open those files in full.
It only does this if `master_plan/` exists, and it's capped in size so it can't
quietly grow into the thing it replaced.

*When to turn it off:* `sandglass execute --no-brief`, if a batch genuinely
needs deep history — an archaeology task, or a block that has to reconcile
something from months ago.

**`sandglass rotate-logs` archives the old entries.**

```bash
sandglass rotate-logs            # keeps the last 5 entries
sandglass rotate-logs --keep 10
```

Older entries move to `master_plan/archive/work_log_archive_<date>.md` and a
pointer line is left at the top of the live file. It does the same for
`prompt_tools/prompt_history.md`. **Nothing is deleted** — it's a move, so the
history is still there, one file over, and still in git.

*Gotcha:* commit the archive file along with the trimmed one. If you commit only
the shortened `work_log.md`, the history looks deleted in the diff.

*When to run it:* once the log passes roughly ten entries. There's no harm in
running it more often; below the threshold it does nothing and says so.

---

## 13. Push notifications (ntfy.sh)

If you're not watching the terminal during a long run, `sandglass execute` can push a
notification via [ntfy.sh](https://ntfy.sh) at every point that matters:

- **You've hit your token limits** ("token limits hit") — including the time the limit is
  expected to refresh, shown in your own local time.
- The wait ends and the queue resumes ("resuming")
- **A markdown-sourced queue crosses a 5% prompt-throughput milestone** — 55%, 60%, 65%,
  and so on — as blocks complete. See "Progress milestones" below.
- The whole queue finishes ("batch complete")
- The batch stops early for any reason — a crash, a block that refused and was left in
  place, or too many stalls in a row — ("batch stopped early" / "no work product" /
  "nothing left to build")

Every one of these arrives even with `--once`, not only the default mode that waits out a
quota and keeps going — each is sent the moment Sandglass detects it, so a short run that
stops on its own tells you exactly as much as a long unattended one does.

### Progress milestones

For a project using the `master_plan/` convention with a markdown-sourced queue, completing
a block checks whether the project's overall done/remaining percentage — the same number
`master_plan/Progress.md`'s "Prompt throughput" section already shows — just crossed a new
5% line. If it did, your phone gets a push ("Sandglass: 60% complete", say), and
`Progress.md` is updated with the current numbers at the same time, so it no longer goes
stale between the times you (or an agent) run "check progress" by hand. Only the throughput
section changes — the phase-by-phase judgment above it is never touched automatically.
Milestones never repeat: once your phone has been told about 60%, it won't be told again
just because a restart re-counted the same blocks.

**Setup** — pick a topic name (something private/hard to guess, since anyone who knows
it can read your notifications — ntfy topics aren't access-controlled by default) and
set it as an environment variable:

```bash
export SANDGLASS_NTFY_TOPIC=your-topic-name
sandglass execute
```

Or keep it in a `.env` file in the directory you run `sandglass` from instead of
exporting it every time — Sandglass loads `KEY=VALUE` lines from `.env` automatically on
startup (no extra dependency; a plain parser, gitignored by convention so it never ends
up committed):

```
SANDGLASS_NTFY_TOPIC=your-topic-name
```

Then subscribe to that same topic in the [ntfy Android/iOS app](https://ntfy.sh) or at
`https://ntfy.sh/your-topic-name` in a browser to receive the pushes.

**If `SANDGLASS_NTFY_TOPIC` isn't set, nothing happens** — no error, no delay, every
notification call is a silent no-op. A failed or unreachable ntfy server is handled the
same way (logged as a warning, never raised) — a notification is a nice-to-have, not
something that should ever break or stall a queue run.

### A visual dashboard

`Progress.md` and the phone pushes above are both text. If you'd rather glance
at a status page while a run is going, `sandglass dashboard` writes one:

```bash
sandglass dashboard              # writes .sandglass/dashboard.html and opens it
sandglass dashboard --no-open    # just write the file, don't launch a browser
```

**Overall progress is the first card on the page** — a slim bar with the
percentage, the same done/remaining/total as `Progress.md`, and, once a couple
of blocks have completed, an **ETA** (`ETA ~1h 20m (around 14:32 UTC)`) worked
out from how fast the last few blocks actually ran. It's a short-term estimate,
not a promise — a quota wait or a switch to a slower model changes the pace it's
based on, and it stays hidden until there's enough recent history to estimate
from at all.

Below that is the current run state (idle, running, waiting out a quota, or
stopped with why), and — if any block in the queue sets a `phase:` (see §4) —
a bar per phase so you can see which stage of a larger project is furthest
along.

If you run with pooled accounts (§6), it also shows an **Accounts** panel: one
line per subscription, green for ready, amber for spent with the time it comes
back, grey for parked, and a count of how many can run right now. Only names and
states appear there — never a token — because the page is written inside your
project directory where any block can read it.

Below that, **External providers** lists the non-Claude endpoints you've set up
(DeepSeek, §4) — green with how many keys are configured, grey if there's no key
yet, red if a vendor has run out of credit mid-run. These are deliberately a
separate panel from your accounts, because they work differently: they're
**pay-per-token**, and **nothing goes to them unless a block asks by name**. A
green dot there means "available if a block asks for it", not "some of your work
is going there". A vendor you've parked (§4) shows grey as `○ parked` with its
key count kept, and on `sandglass ui` its button reads **Enable** instead of
**Park**.

One thing that panel can only show *during* a run: **out of credit**. Sandglass
tracks a spent balance for the length of one run and never writes it down —
a balance is fixed by paying, not by waiting, so remembering it overnight would
bench a freshly topped-up key for no reason. Open the page outside a run and
you'll see the key count, not the balance.

It's a plain file, not a running web server: nothing to leave open, nothing
to remember to shut down. `sandglass execute` rewrites it after every
completed block, and the page itself reloads every 8 seconds, so a browser
tab left open during a long run keeps catching up on its own — close it any
time, reopen it with the command above.

### Buttons instead of typing — `sandglass ui`

The dashboard above is a **display**: it shows you things, but you can't click
anything, because a page opened straight from a file isn't allowed to start
programs on your computer. If you'd rather press a button than type
`sandglass execute`, use this instead:

```bash
sandglass ui                 # prints a link and opens it in your browser
sandglass ui --no-open       # just print the link
```

The page looks the same, with a **Run** card added at the top:

- **▶ Run queue** — starts the queue, exactly as if you'd typed
  `sandglass execute`. The output appears live in the page as it happens, so you
  don't need to watch the terminal.
- **■ Stop** — stops it the same way pressing Ctrl-C would: it finishes tidying
  up and your queue is left exactly as it was, nothing lost.
- **Park / Enable** on each account row — the same thing as
  `sandglass accounts --disable` / `--enable` (§6), one click.

A **Queue** card sits underneath it. Everything on it is free — none of these
buttons sends a prompt to a model:

- **Show queue** — what's queued right now, with each block's model and effort.
- **Check for problems** — the pre-flight check (§3): blocks that reference a
  file that doesn't exist, empty blocks, bad effort values. Worth a click before
  a long run; it costs nothing and catches the mistakes that waste one.
- **Dry run** — preview the whole run without sending anything.
- **Why did it stop?** — the reason the last run ended. Read this before
  starting another one.
- **Clear queue** — empties Sandglass's copy of the queue. It asks you to click
  a second time to confirm, and refuses entirely while a run is going.

**About Clear queue:** it is less alarming than it sounds. If your blocks came
from a markdown file (§5) they are still in that file and get re-imported on the
next run — clearing is in fact the normal repair when you've edited
`future_prompts.md` and Sandglass is still holding the older copy. The one case
where it does lose something is blocks you typed in directly with
`sandglass queue add`, which have no file behind them.

**Gotchas, and when not to use it:**

- **Leave the terminal window open.** This one is not a background service — the
  window running `sandglass ui` *is* the program. Closing it, or pressing Ctrl-C,
  shuts the page down and stops any run it started.
- **Treat the link as a password.** It contains a key, and anyone who has it can
  start runs on your machine. Don't paste it into chat, an issue, or a
  screenshot. It changes every time you start the command, so an old one is
  harmless.
- It only listens to your own computer — nobody else on your network can reach
  it, even if they know the port.
- For an unattended overnight run, plain `sandglass execute` is still the right
  thing. This is for when you're around and want to watch and steer.

### Sleep time — silencing notifications overnight

A run left going overnight will very often hit a token limit at 2am and resume at 5am.
Without this, that's two phone buzzes while you're asleep, about something you can't do
anything with until morning.

So notifications are **held between 22:00 and 06:00 by default.** You don't have to turn
this on — it's already on the first time you run Sandglass.

```bash
sandglass sleeptime              # show the window, and whether it's active right now
sandglass sleeptime 22 6         # set it: from 22:00 to 06:00
sandglass sleeptime 23:30 7      # half-hours work too
sandglass sleeptime --off        # notify at any hour
sandglass sleeptime --on         # turn it back on, same window as before
```

Times are your computer's own local clock, on a 24-hour scale — `22` is 10pm, `6` is 6am.
A window that runs past midnight (the normal case) is expected and handled.

**Gotchas — read this part:**

- **The run itself is completely unaffected.** Sandglass keeps waiting out the limit and
  resuming through the night exactly as it always did. The only thing that changes is
  whether your phone tells you about it.
- **Silenced notifications are gone, not delayed.** You will *not* get a pile of them at
  06:00. By then the batch has moved on and those alerts describe a situation that no
  longer exists — a stack of stale 3am messages is more confusing than none. Check the
  terminal, or `sandglass history`, to see what happened while you slept.
- **This includes bad news.** "Batch stopped early" is silenced too. If a run breaks at
  1am, you find out when you look, not when it happens. If you're running something you
  genuinely need to be woken for, `sandglass sleeptime --off` first.
- **It applies to every project, not just the one you set it in.** Unlike the queue
  source, this is one setting for you as a person, saved in your user folder
  (`~/.sandglass/settings.json`). Set it once, anywhere.
- If nothing is being silenced when you expect it to be, check whether a
  `SANDGLASS_QUIET_HOURS` variable is set in your environment or `.env` — it overrides
  what you saved, and `sandglass sleeptime` will say so when it's in play.

---

## 14. Scaffolding a new Claude Code project

Two commands set up a new project with the same `CLAUDE.md` + `master_plan/` +
`prompt_tools/` convention this project itself uses:

```bash
sandglass new-claude-project            # scaffold into the current directory
sandglass new-claude-project ./my-app   # or into a given path
```

This creates:
- `CLAUDE.md` and `AGENTS.md` — two identical copies of a generic rules template. Fill in its
  "# This project" section for each project; the rest is the shared way of working.
- `master_plan/` — `human_idea.md`, `MASTER_ARQ_SYSTEM_MAP.md`, `SYSTEM_MAP.md`, `ROADMAP.md`,
  `Progress.md`, `work_log.md`, `user_manual.md`. Most start **empty**; `ROADMAP.md`,
  `Progress.md` and `work_log.md` start with a layout to fill in.
- `prompt_tools/` — `future_prompts.md` and `prompt_history.md` (empty), `context.md` (a layout)
  and `count_blocks.py` (counts done and remaining prompts for `Progress.md`)

**Anything that already exists at the target is left alone** (reported as "Skipped") —
safe to re-run on a project that's already partly set up; it only fills in what's missing.

**Keeping the template current** — the bundled `CLAUDE.md` doesn't update itself when you
edit a project's `CLAUDE.md`. After making changes you want future scaffolds to carry
forward, adopt them explicitly:

```bash
sandglass claude-md-update             # adopts ./CLAUDE.md as the new template
sandglass claude-md-update path/to/CLAUDE.md   # or from a specific file
```

The next `sandglass new-claude-project` run anywhere will copy that updated content.

**Only the shared rules are copied.** The template starts with a **"# This project"**
section of `<…>` placeholders (what the project is, stack, how to run and test it, deploy).
Fill that section in for each project; `claude-md-update` never copies it back, so one
project's details can't end up in every new project.

**Gotcha:** a `CLAUDE.md` with no `# This project` heading is refused and the template is
left as it was, because Sandglass can't tell its project rules from the shared ones. Move
the project-specific parts under that heading first.

To point at a self-hosted ntfy server instead of the public `ntfy.sh`:

```bash
export SANDGLASS_NTFY_SERVER=https://your-ntfy.example.com
```

