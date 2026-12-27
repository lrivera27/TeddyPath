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
scripts that can safely retry. TeddyPath waits for scripts and checks
to finish without a time limit. Interrupt the runner to stop a stuck step.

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
