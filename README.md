# TeddyPath

Design named skills and reveal its instructions one at a time.

On Windows, double-click start.cmd. Otherwise use Node 22.12+ and run
`npm ci` then `npm start`. Open http://127.0.0.1:47831.
Keep one server running. All skills and their progress live in skill.json beside the server,
outside version control. Any local client with access to the port can edit the draft.

## Try it

1. Open a skill in **My skills** or select **+ New skill** and give it a unique name. Enter instructions in order. Save writes the draft. Save & run begins step one.
2. Complete each step in the browser or through MCP. Completion is self-reported.
3. **My skills** keeps your place when switching skills. Back to editor ends the run and restores the full draft.

## Try it with Codex

Start the server first, then open this folder as a trusted Codex project in a new session.
The project config points to http://127.0.0.1:47831/mcp.
Try “Use TeddyPath to open Name a skill and add a third step asking for feedback.”
Saved changes appear in the browser automatically. Unsaved edits stay local.

In a fresh chat, try “Use TeddyPath to start Name a skill. Follow each instruction,
wait for my answer when needed, then complete that step. Stop at done.”

- list returns skill IDs, names, step counts and progress. create takes name and steps.
- inspect takes an ID and returns the editable steps or the active step.
- save takes id, steps, an optional name and the latest revision.
- start and complete take id and the latest revision. On conflict, inspect again.
- Only the browser can return to editing. Start a fresh chat to avoid previous draft context.

There is no background wake-up or automated check yet.
Run `npm test` for an MCP client and HTTP integration test.
