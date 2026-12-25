# TeddyPath

Build standalone agent skills in a local editor.

On Windows, double-click start.cmd. Otherwise use Node 22.12 or newer,
run `npm ci` and `npm start`, and open http://127.0.0.1:47831.
Drafts and preview progress are stored locally in skill.json.

1. Create or open a skill. Give it a name and describe when to use it.
2. Write one instruction per step. For a Python step, describe the desired behavior.
   The agent writes and runs the code at use time with its own permissions.
3. Preview the sequence, then return to the editor and select **Save & export ZIP**.
4. Extract the whole skill folder into your project's `.agents/skills/` for Codex
   or `.claude/skills/` for Claude Code. Start a new session and request the skill by name.

The ZIP contains SKILL.md and linked Markdown files under references/.
The agent follows the links in sequence. Step order is guided by instructions,
not enforced by a runtime. Python steps require an agent with Python access.
You can close the editor after export. Re-export to distribute later edits.

Run `npm test` to check the library, preview and exported files.
