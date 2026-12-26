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

For structured steps, replace the `--step` arguments with
`--steps-file steps.json`. The file holds a UTF-8 JSON array in execution
order. For example, the second step below consumes the first step's output.

```json
[
  {"instruction": "Extract the decisions.", "output": "decisions"},
  {"title": "Report", "instruction": "Summarize the decisions.", "inputs": ["decisions"]}
]
```
