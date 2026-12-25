# TeddyPath

Create standalone Claude skills with a local editor. On Windows, double-click
start.cmd. Otherwise use a current Node.js release (minimum 18.15), run `npm ci` and `npm start`,
then open the private link printed in the terminal. Keep that link to yourself.
Close the launcher to end the session.

The Windows launcher uses Node from PATH or beside start.cmd. First launch
uses npm ci if node_modules is missing, so it needs npm and package access.

1. Select your skills directory in the folder dialog. TeddyPath uses the
   selected folder directly. Cancel to leave it unset or use **Change folder**
   to switch later. On Linux the dialog requires Zenity.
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

Run `npm test` to test installation, preview and conflict handling in temporary folders.

## Try the standalone runner prototype

With Python 3.11+ on PATH as `python`, run `node examples/demo/demo.js` and
open the printed local address. Try the missing file, use the sample, then finish.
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

## Python development

Install mypy in a development environment with `python -m pip install mypy==2.5.0`.
Run `python -m mypy` at the repository root after Python changes.
The standalone skill needs only Python 3.11+ and the standard library.
