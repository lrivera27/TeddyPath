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

## Create a skill

1. Select your skills directory in the folder dialog. TeddyPath uses the
   selected folder directly. Cancel to leave it unset or use **Change folder**
   to switch later.
2. Create a skill, give it a unique name and describe when to use it.
   For Python steps, describe what the agent should write and run.
3. **Preview** updates the local draft in skill.json without installing it.
   **Save** writes SKILL.md and linked Markdown steps directly to the location
   shown in the editor. The first save fixes the folder name.
4. Ask Claude Code to use the skill by name. The editor can be closed.
   Step order is guided by instructions. Python steps require Python access.

The library lists TeddyPath drafts and skills only. Copies with the generated
SKILL.md instructions and first step intact open read-only. Save refuses to replace unrelated folders or externally edited files.

## Using TeddyPath with others

Each person launches their own copy of the editor under their own OS account.
The editor listens on a local port and generates a new private link per session.
Drafts (`skill.json`) and preferences (`config.json`) live in `%LOCALAPPDATA%\TeddyPath` on Windows,
or `~/.local/share/TeddyPath` when LOCALAPPDATA is unset. Accounts that share
an OS profile also share its drafts.

TeddyPath creates config.json after a successful choice. Missing, invalid or
unavailable locations reopen setup. No skills directory is created until Save.
The earlier skill.json.location preference is ignored. Choose your location once
after upgrading. Existing drafts stay in skill.json.

Share a finished skill by sharing its folder, including references. Anyone
with access to a shared project can read the skills saved there. Other users
can run them without TeddyPath and view them read-only in the editor.

If upgrading from the repository-local prototype, copy your own skill.json
into your profile's TeddyPath folder before starting, only if no library
already exists there. A shared checkout's old library is never imported
automatically.

## Build and test offline

From the checkout run:

```text
python -I -S -B tests/test_app.py
python -I -S -B build.py
```

Copy just `dist/TeddyPath.pyzw` to another computer with the prerequisites
above. The archive includes the editor and its local UI. It excludes personal
settings, drafts, tests and examples. To print a private local link for manual
testing, use `python -I -S -B TeddyPath.pyw --no-browser`.

## Try the standalone runner prototype

Run `python -I -S -B TeddyPath.pyw --demo` from the checkout. Try the missing file, use the sample, then finish.
This single-user demo plays the agent role through buttons and a sample reply.
The input check, counting script and result check actually run.

The example under `examples/duplicate-check` runs independently from the editor.
To try it directly, start in the repository root and run these commands in order.
Replace RUN_DIR with the first line printed by start. The first next deliberately
fails. The next call retries with a six-row sample. Explain the result before
the final next. The run directory retains the input path and report until removed.

```text
python examples/duplicate-check/runner.py start
python examples/duplicate-check/runner.py next "RUN_DIR"
python examples/duplicate-check/runner.py next "RUN_DIR" examples/demo/orders.csv
python examples/duplicate-check/runner.py next "RUN_DIR"
```

Only run scripts from trusted skills. This example explores a TOML format.
The editor still saves the existing Markdown format.
