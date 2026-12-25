# TeddyPath

Create standalone Claude skills with a local editor. On Windows, double-click
start.cmd. Otherwise use Node 22.12 or newer, run `npm ci` and `npm start`,
then open http://127.0.0.1:47831.

1. **My skills** starts in your personal `~/.claude/skills` directory.
   Under **Change location**, enter an existing project folder or its
   `.claude/skills` path. The browser remembers the last location.
2. Create a skill, give it a unique name and describe when to use it.
   For Python steps, describe what the agent should write and run.
3. **Preview** updates the local draft in skill.json without installing it.
   **Save** writes SKILL.md and linked Markdown steps directly to the location
   shown in the editor. The first save fixes the folder name.
4. Ask Claude Code to use the skill by name. The editor can be closed.
   Step order is guided by instructions. Python steps require Python access.

TeddyPath lists immediate subfolders containing SKILL.md. Other skills open
read-only. Save refuses to replace unrelated folders or externally edited files.
Keep skill.json to retain editable drafts and the record of previous saves.

Run `npm test` to test installation, preview and conflict handling in temporary folders.
