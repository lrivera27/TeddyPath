# TeddyPath

Create standalone skills in a local desktop window. TeddyPath uses only
Python 3.11+ with its standard Tk folder dialog and a browser already on
the computer. The editor, build, tests and demo work offline.

## Open the app

On Windows, double-click **TeddyPath.pyzw**. If Windows asks which app
to use, choose the installed windowed Python interpreter (`pythonw.exe`).
From this checkout, double-click **start.cmd** or **TeddyPath.pyw**.

TeddyPath opens an Edge or Chrome app window on Windows. If neither is
found, it asks the system browser to open the local page. Closing the
window ends the local session after a short delay. No background service
or account is required.

## Create and extend skills from a terminal or coding agent

From the checkout, run these commands with Python 3.11 or later. If the
editor already has a skills folder selected, skip `configure`. It changes
the shared folder preference and requires an existing directory.

```powershell
python -m teddypath configure "C:\My Skills"
python -m teddypath list
python -m teddypath create "Review notes" --description "Review meeting notes" --step "Read the notes."
python -m teddypath append "Review notes" --step "Identify decisions." --step "List open questions."
```

With the portable app, replace `python -m teddypath` with
`python TeddyPath.pyzw skills`. Neither form opens a window.

Use the display name from `list`. Matching ignores case. Only local drafts
can be extended. By default both commands publish the complete draft,
including any pending edits. Add `--draft` to validate and save locally
without changing installed files. Reopen an already running editor to see
changes. Each successful append adds the steps again, so check the count
before retrying. Success returns JSON on stdout. A save failure returns
JSON on stderr and a nonzero exit code.

In Skill details, **Who can start this skill?** defaults to **You or the model**.
Choose **Only you** to require explicit invocation in Codex or Claude Code.
Use `--no-model-invocable` with `create` or `append` for the same behavior.
Appending preserves the current setting unless you pass that flag or
`--model-invocable`. Save to apply changes to the installed skill.

For structured steps, replace the `--step` arguments with
`--steps-file steps.json`. The file holds a UTF-8 JSON array in execution
order. For example, the second step below consumes the first step's output.

```json
[
  {"instruction": "Extract the decisions.", "output": "decisions"},
  {"title": "Report", "instruction": "Summarize the decisions.", "inputs": ["decisions"]}
]
```

## Automate repeated setup before showing the model its task

Use a trusted Python file for repeatable work. Attach a check to keep the
next instruction hidden until the result is usable. For example, from
this checkout with a skills folder configured, run these commands once.

```powershell
python -m teddypath create "Start task" --draft --script examples/worktree/prepare.py --verify examples/worktree/verify.py --input repo --input branch --input worktrees --output worktree
python -m teddypath append "Start task" --step "Inspect the requested change in this worktree." --input worktree
```

The skill bundles both files. From the saved `start-task` folder, save
the repository and worktree paths once. Each run then needs only a branch.

```powershell
python -I -S -B -X utf8 scripts/run.py config "repo=C:\Projects\Sample" "worktrees=C:\Worktrees\Sample"
python -I -S -B -X utf8 scripts/run.py start branch=task-5
```

This example requires Git and a clean checkout of `main`. It pulls
`origin main` with `--ff-only` and creates a worktree at
`C:\Worktrees\Sample\task-5`. The check confirms the path,
repository, branch, commit and clean status. An existing matching worktree
can be reused. The scripts leave conflicting worktrees intact.

Each `--input` becomes one positional argument in order. The check receives
the same arguments and the result on stdin. Only after both files exit
successfully does the runner pass the path to the model. On failure, fix
the issue and run `python -I -S -B -X utf8 scripts/run.py next "RUN_DIR"`
with the printed run directory. The pending step runs again, so write
scripts that can safely retry. Scripts and checks have no timeout by default.
Set **Python settings → Timeout** on a step to limit each process separately
to 1–86,400 seconds. The JSON field is `timeout_seconds`.

## Test a workflow offline with mocks

Open a board and choose **Test offline**. A new test starts with editable
samples for every input, script, check and model answer. This works on
unsaved boards and unimplemented briefs. Nothing in the skill runs by default.

1. Name the test and replace the sample inputs. Choose **Use real Python**
   to run the available scripts and checks. On any card, switch a dependency
   such as an online lookup to **Mock output** or **Fail script**. Type the
   exact output, use **Load text** for a UTF-8 file, or fill a result route.
2. Choose each check independently. For example, use **Run real check**
   to validate a mocked response or a model answer. Model steps always
   use sample answers. **Mock all** turns real execution off for this test.
3. Choose **Run test**. Review the selected Python files before confirming.
   The editor saves any unsaved board as a local draft before running real
   code. It never publishes a skill to run a test.
4. Open a visit in **Step trace** to inspect its inputs, output and check.
   **Use results as mocks** captures a real script's outputs and failures
   across its visits, leaving the check selection intact.
5. Choose **Use as expected result** to compare the path, arguments, previous
   results, verifier stdin, real intermediate outputs, failure stage and exact
   final stdout on later runs. An expected block counts as a passing test.

**Add response** supplies a different response for a retry, loop pass or
return visit. The final response repeats on later visits. A failed attempt
never publishes its output. Another response retries the same step. With
no further response the step stays blocked.

### Keep a suite for each skill

Use **New test** or **Duplicate** to add cases. Choose **Save suite** (or
**Save draft & suite**) to keep them in the local TeddyPath profile. **My
skills** shows the saved count. **Run suite** runs the cases in order,
shows the totals and opens the first failure. Select any test to see its
trace. Results stay in the window. **Stop test** cancels active Python.

**Save JSON** downloads the current case. **Export suite** downloads all
cases. **Open JSON** reads either format without executing it. The data
is plaintext and can contain real outputs. Review it before sharing.
Keep it outside the published skill. Tests ignore saved input paths and
never create live checkpoints or history. Normal `start` and `next` always
use the real skill.

**Only run trusted Python.** Each real test has a fresh temporary copy
of its selected scripts and shared modules, a private working folder and
`TEDDYPATH_STATE_DIR`. Relative file paths start in that working folder.
For local input files, use absolute paths to disposable fixtures. State
persists across retries within a test. Python runs with a limited environment
and a 30-second timeout per process unless the step sets another timeout.
The test launcher blocks ordinary Python socket calls and child-process
launches. It cannot sandbox arbitrary code. Real scripts can still read
or change local files, and cancellation cannot undo those changes.

### Try four tests with a real calculation

From the checkout with a skills folder configured, create an example that
reads a list of prices, totals them and verifies the result.

```powershell
python -m teddypath create "Order totals" --draft --script examples/orders/read_prices.py --input order_file --output prices
python -m teddypath append "Order totals" --script examples/orders/total.py --verify examples/orders/check_total.py --input prices --output total
```

Open **Order totals → Test offline → Open JSON** and select
[`examples/orders/orders.suite.json`](examples/orders/orders.suite.json).
Choose **Run suite**. The tests mock the file read, run the real calculation
and check, and cover two items, an empty order, a rejected negative total
and an invalid price. All four should pass without any order files.

### Replay a case or suite from a copied skill

From a saved skill folder, use Python 3.11+ to create a starter file.
Skip the first command if you already saved a case in the editor.
Re-save older skills in TeddyPath to get the updated runner.

```powershell
python -I -S -B -X utf8 scripts/run.py mock --template ../example.mock.json
python -I -S -B -X utf8 scripts/run.py mock ../example.mock.json
```

To run the order suite, save a copy of `orders.suite.json` beside the
skill folder. Review the files first. Real operations require explicit
`--allow-real` on every invocation. Use `--test` to select one name.

```powershell
python -I -S -B -X utf8 scripts/run.py mock ../orders.suite.json --allow-real
python -I -S -B -X utf8 scripts/run.py mock ../orders.suite.json --allow-real --test "Two items"
```

`--template` refuses to overwrite an existing file. Omit the filename to
print the template. The runner accepts UTF-8 JSON files up to 1 MiB.
Each card has a list of responses keyed by its step ID or, if unnamed,
its one-based card number. Give steps IDs to keep them stable across edits.
Supply all inputs and cards, including branches you plan to skip.

For the **Start task** example above, open
[`examples/worktree/offline.mock.json`](examples/worktree/offline.mock.json).
It simulates a failed setup, a successful retry and a verified handoff to
the instruction. No Git commands run and no worktree is created.

- Use `{"stdout":"ready\n","check":true}` for a checked script, or
  `{"error":"Busy"}` for a script failure. A script failure skips its check.
- Use `{"script":"real","check":"real"}` to run both files, or
  `{"stdout":"ready","check":"real"}` to run just the verifier.
- Use `{"answer":"go"}` for a model reply and `{"answer":""}` for a simple
  acknowledgement. Supply `check` only for a configured verifier.
- A suite holds a `tests` array of objects with unique `name` and `case`
  fields. Its report includes `passed_count`, `failed_count` and one result
  per test. A failed test leaves the rest of the suite runnable.
- The JSON report contains `passed`, `actual` and the visited `trace`. Copy
  `actual` to the case's optional `expect` field to require that result.
  Omit `expect.calls` to compare just the path, final stdout and failure
  stage. A run ending on a model step has `null` stdout. A script can
  return an empty string. The command exits with code 1 for an unexpected
  block, mismatch or invalid case. Invalid cases report `BLOCKED` on stderr.

## Choose the next step from a script result

In **Routing**, give each destination a step ID. On the deciding Python
step, add one result route per possible answer. For an unconditional jump,
choose **After success**. Unconfigured steps continue in order. Choose
**Finish** to end early. Preview lets you select a simulated result.

For example, save this JSON as `review.json` and pass it to
`python -m teddypath create "Review" --steps-file review.json`.

```json
[
  {"id":"ask", "instruction":"Ask for change, drop or go.", "output":"decision"},
  {"script":"import sys\nfrom shared.decision import normalize\nprint(normalize(sys.argv[1]))",
   "inputs":["decision"], "timeout_seconds":15,
   "modules":{"decision":"def normalize(value: str) -> str:\n    return value.strip().lower()"},
   "routes":{"change":"revise", "drop":"END", "go":"implement"}},
  {"id":"revise", "instruction":"Revise the plan.", "next_step":"ask"},
  {"id":"implement", "instruction":"Implement the approved plan."}
]
```

The runner matches stripped stdout after the check passes. An unknown
answer leaves the script pending. If the preceding question supplied a
named input to that script, correct it in the same run. For example, after
`decision=looks good`, use `python -I -S -B scripts/run.py next "RUN_DIR" decision=go`.
The runner checks the replacement against the question’s verifier, if
configured, then reruns the router. Each input produced by another step must
be available on every path to its consumer. Use either routes or fixed
loops in one skill. After 100 automatic transitions in a routed skill,
use `next` to continue from the saved step.

Add trusted .py files under **Python settings** on any card. Each file
belongs to that card and is available to all scripts and checks under
`scripts/shared/`. Use absolute imports such as `from shared.git import status`.
Only bundled helpers and the standard library are supported.

New runs can resume after changes to titles or instruction wording.
Keep step IDs stable. Changes to routes, bindings, timeouts or bundled
source in the plan require a fresh run. Older checkpoints need their
original skill.toml until first advanced by the new runner.

## Keep script state for one run

Each `start` creates a new session. Scripts and checks receive its absolute
`script-state` folder path in `TEDDYPATH_STATE_DIR`. For example, a script
can count attempts across calls to `next` without changing its output.

```python
import os
from pathlib import Path

attempts = Path(os.environ["TEDDYPATH_STATE_DIR"]) / "attempts.txt"
count = int(attempts.read_text(encoding="utf-8")) if attempts.exists() else 0
attempts.write_text(str(count + 1), encoding="utf-8")
```

Files persist across steps, loops, failed checks and retries. Use a fresh
directory for each `start --directory`. Leave the runner's `state.json`
alone. Delete the run directory when you no longer need its files or progress.

## Manage local runs

From the generated skill folder, use these commands in another terminal.

```text
python -I -S -B scripts/run.py history
python -I -S -B scripts/run.py cancel "RUN_DIR"
python -I -S -B scripts/run.py clean "RUN_DIR" --yes
```

History lists run folders, UTC update times and pending step numbers
(`null` means complete). The local index under TeddyPath’s profile
stores folder paths and run IDs. State and script files are plaintext.
Avoid sensitive inputs. Cancel stops the active Python script or check.
It cannot undo side effects or guarantee termination of subprocesses
launched by that script. Inspect the pending step before retrying.

Clean permanently removes a registered run’s `state.json`, its entire
`script-state` tree and its index entry. Other files in the run folder
stay in place. Active runs must stop first. Re-save existing skills to
bundle the new runner. History covers runs started with that runner.

## Find saved paths

Run `python -m teddypath config` from the checkout to locate the editor
settings, selected skills folder and local paths directory. Inside a skill,
`python scripts/run.py config` shows its exact settings file, saved paths
and remaining inputs without starting the workflow. Only save paths for
declared inputs. Relative paths become absolute when saved.

Passing a value to `start` overrides the saved path for that run.
Use `python scripts/run.py config --clear` to forget the folder's paths.
Settings stay under the user's TeddyPath profile, outside the skill.
Moving or copying the skill to another folder gives it separate settings.
Save an older skill again in the updated editor to refresh its runner.
