# TeddyPath

Design standalone skills on a local board. Use Python 3.11+ and an installed
browser. No package installation or internet connection is needed.

## Open the editor

On Windows, double-click `start.cmd`, `TeddyPath.pyw` or the built
`TeddyPath.pyzw` (open with `pythonw.exe`). On other systems run
`python -I -S -B TeddyPath.pyw`. Windows uses an Edge or Chrome app
window when available. Closing the window ends the local session.
Use `--no-browser` to print a private local link.

Choose an existing skills folder with the Tk dialog or enter a local path.
Drafts, card positions and the folder preference stay in
`%LOCALAPPDATA%\TeddyPath` or `~/.local/share/TeddyPath`.

## Make a skill

1. Name the skill and select a card. Drag cards to arrange them, drag the
   background to pan, scroll to zoom and press `0` to fit. Only **Earlier**
   and **Later** change the order of existing steps.
2. Write an instruction, describe a **Python task** for the agent or paste
   or import a trusted Python **Script**. Use the Python 3.11 standard
   library. Named inputs arrive in order in `sys.argv[1:]`. Print the result,
   name it and select it as an input on a later card. Use paths for large values.
3. An optional Python check receives the same arguments and the result on
   stdin. A nonzero exit keeps the step pending. **Preview** validates
   the plan and shows the generated files without running authored code.
4. **Save skill** writes to the selected folder, protecting unrelated files
   and external edits. Its menu can save an unfinished draft or **Export a
   copy** to another parent folder without changing the library.

Copy the entire finished folder and follow `SKILL.md` without TeddyPath.
Short instructions fit in one file. Longer plans use linked references.
Individual scripts run directly. Consecutive scripts or checks include
their own Python runner and `skill.toml`. Keep the printed run directory
for retries and remove it when done. Only run code you trust.

## Test and build offline

```text
python -I -S -B -m unittest discover -v
python -I -S -B build.py
```

Distribute only `dist/TeddyPath.pyzw`. From source, add `--demo` to the
editor command to try the CSV example with a missing input and a retry.
