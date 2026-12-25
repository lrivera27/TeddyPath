# TeddyPath

Create standalone Claude skills with a local editor. On Windows, double-click
start.cmd. Otherwise use a current Node.js release (minimum 18.15), run `npm ci` and `npm start`,
then open the private link printed in the terminal. Keep that link to yourself.
Close the launcher to end the session.

The Windows launcher uses Node from PATH or beside start.cmd. First launch
uses npm ci if node_modules is missing, so it needs npm and package access.

1. Choose the skills location on first launch. The personal suggestion comes
   from the current user's home directory. You can instead paste the full path
   of an existing skills directory or select project mode to use .claude/skills
   under an existing project. TeddyPath remembers the location in your user profile.
   If a folder is unavailable, select another under **Change location**.
2. Create a skill, give it a unique name and describe when to use it.
   For Python steps, describe what the agent should write and run.
3. **Preview** updates the local draft in skill.json without installing it.
   **Save** writes SKILL.md and linked Markdown steps directly to the location
   shown in the editor. The first save fixes the folder name.
4. Ask Claude Code to use the skill by name. The editor can be closed.
   Step order is guided by instructions. Python steps require Python access.

TeddyPath lists immediate subfolders containing SKILL.md. Other skills open
read-only. Save refuses to replace unrelated folders or externally edited files.
## Using TeddyPath with others

Each person launches their own copy of the editor under their own OS account.
The editor listens on a local port and generates a new private link per session.
Drafts and the last location live in `%LOCALAPPDATA%\\TeddyPath` on Windows,
or `~/.local/share/TeddyPath` when LOCALAPPDATA is unset. Accounts that share
an OS profile also share its drafts.

Share a finished skill by sharing its folder, including references. Anyone
with access to a shared project can read the skills saved there. Other users
can run them without TeddyPath and view them read-only in the editor.

If upgrading from the repository-local prototype, copy your own skill.json
into your profile's TeddyPath folder before starting, only if no library
already exists there. A shared checkout's old library is never imported
automatically.

Run `npm test` to test installation, preview and conflict handling in temporary folders.
