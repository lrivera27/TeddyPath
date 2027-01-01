# Build triage

Investigate a failed installer, compare it with a passing build and leave
a handoff for the next session. This six-card example runs offline with
Python 3.11+ and fictional build records. It makes no Git or service calls.

## Give this prompt to another model

> From the TeddyPath repository root, run
> `python -I -S -B -X utf8 examples/build-triage/prepare.py` once. Keep
> the absolute folder it prints. Open `build-triage/SKILL.md` inside that
> folder and follow it from the skill directory. Use the sibling
> `workspace` folder as the absolute workspace input and 842 as the build ID.
> Find out why the Windows smoke test failed. Compare with build 841, cite
> the two filenames from the logs, and suggest a fix. Save a short handoff
> in the demo workspace and verify it. Start a fresh run for 842 in the same
> workspace and confirm the handoff is there. Finish both runs. Use only
> the current card's guide and tools. Leave Git and my real projects alone.

## What the model gets

The first two scripts read [the sample catalog](builds.toml), take a
snapshot for the run, and select a route. Only the current card's tools
appear. The runner supplies the workspace and selected ID where needed.

| Start with | First instruction | Optional tools |
| --- | --- | --- |
| `842` failed | Diagnose the failure | `stage_log(stage)`, `compare(other_id)`, `keep_finding(note)` |
| `843` running | Check progress | `job_status()`, `keep_finding(note)` |
| `841` passed | Summarize the build | `save_handoff(note)`, `read_handoff()` |

On 842 or 843, `next` collects any working note and opens the same summary
card as 841. Its tools replace the earlier ones. A plain `next` finishes
the summary without writing a handoff. No card requires a tool call.

## Walk through a failure yourself

From the repository root in PowerShell, create a disposable copy with
[prepare.py](prepare.py). It prints a fresh directory containing the
standalone skill and a sample workspace. It leaves your selected library
and installed skills alone. Keep the returned path to reuse this workspace.

```powershell
$demo = python -I -S -B -X utf8 examples/build-triage/prepare.py
$workspace = Join-Path $demo 'workspace'
$run = (New-Item -ItemType Directory -Path (Join-Path $demo 'first run')).FullName
Push-Location (Join-Path $demo 'build-triage')
python -I -S -B -X utf8 scripts/run.py start --directory "$run" "workspace=$workspace" build_id=842
python -I -S -B -X utf8 scripts/run.py tool "$run" compare other_id=841
python -I -S -B -X utf8 scripts/run.py tool "$run" stage_log stage=package
python -I -S -B -X utf8 scripts/run.py tool "$run" stage_log stage=smoke
python -I -S -B -X utf8 scripts/run.py tool "$run" keep_finding "note=Smoke still uses the unversioned filename."
python -I -S -B -X utf8 scripts/run.py next "$run"
```

Packaging wrote `dist/setup-2.4.exe`. The smoke job tried to open
`dist/setup.exe`. The installer never launched, so the evidence supports
fixing the file lookup before drawing conclusions about the installer.

The following call explicitly creates or replaces
`workspace/build-842/handoff.txt` in the demo. Skip it to keep the
investigation private to this run.

```powershell
python -I -S -B -X utf8 scripts/run.py tool "$run" save_handoff "note=d19ef83 packaged setup-2.4.exe. Read the filename from the packaging manifest and rerun smoke."
python -I -S -B -X utf8 scripts/run.py tool "$run" read_handoff
python -I -S -B -X utf8 scripts/run.py next "$run"
$again = (New-Item -ItemType Directory -Path (Join-Path $demo 'second run')).FullName
python -I -S -B -X utf8 scripts/run.py start --directory "$again" "workspace=$workspace" build_id=842
python -I -S -B -X utf8 scripts/run.py next "$again"
python -I -S -B -X utf8 scripts/run.py next "$again"
Pop-Location
```

The fresh run shows the previous handoff. Its working note starts empty.
Try 843 and 841 with the same workspace to see different tool sets.
For a long note, supply `--value-file "note=path-to-a-UTF-8-file"` in
place of `"note=..."`.

## Adapt this example

To have another model build a skill of your own, replace the bracketed
task in this prompt.

> Build a TeddyPath skill for [my task]. Read
> `examples/build-triage/skill.toml` for the routing and tool patterns
> and `examples/builds/steps.json` for the simpler authoring format.
> Put routine work in Python. Give each instruction only the optional
> tools useful there. Bind known inputs so I never have to repeat them.
> Keep machine paths configurable and shared logic in one module. Let
> me finish without calling optional tools. Show a working example with
> local fixtures, including what the first card looks like, how to call
> a tool, and what changes after `next`.

In `stage_log(stage)`, for example, the runner supplies `build_id` from
the card's inputs as `sys.argv[1]`. The model supplies only `stage`,
which arrives as `sys.argv[2]`.

- **Change the data** in the prepared workspace's `builds.toml`. A new run
  sees the update. The current run keeps its snapshot.
- **Change shared behavior** in `modules.triage` in [skill.toml](skill.toml).
  That file is the complete editable plan, including section instructions,
  routes, tool signatures, and Python sources. The helper generates fresh
  files from it. Avoid editing generated copies by hand.
- **Use the editor** by choosing **My skills → Open skill.toml** and selecting this plan,
  or run the command below from a configured checkout. It creates a local
  draft. Choose **Preview → View files** to inspect the generated files.

```powershell
python -m teddypath create "Build triage" --steps-file examples/build-triage/skill.toml --draft
```

The generated skill can move independently of this checkout. Point it at
a workspace containing `builds.toml` on its new machine. To save that path
once, run `python -I -S -B -X utf8 scripts/run.py config "workspace=PATH"`
from the skill directory. The path stays in that machine's local profile.
