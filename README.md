# TeddyPath

Design one skill and reveal its instructions one at a time.

On Windows, double-click start.cmd. Otherwise use Node 22.12+ and run
`npm ci` then `npm start`. Open http://127.0.0.1:47831.
Keep one server running. The draft and progress live in skill.json beside the server,
outside version control. Any local client with access to the port can edit the draft.

## Try it

1. Enter instructions in order. Save writes the draft. Save & run begins step one.
2. Complete each step in the browser or through MCP. Completion is self-reported.
3. Back to editor ends the run and restores the full draft.

## Try it with Codex

Start the server first, then open this folder as a trusted Codex project in a new session.
The project config points to http://127.0.0.1:47831/mcp.
Try “Use TeddyPath to inspect the skill and add a third step asking for feedback.”
Saved changes appear in the browser automatically. Unsaved edits stay local.

In a fresh chat, try “Use TeddyPath to start my skill. Follow each instruction,
wait for my answer when needed, then complete that step. Stop at done.”

- inspect returns the editable steps or the active step.
- save takes steps and the latest revision.
- start and complete take the latest revision. On conflict, inspect again.
- Only the browser can return to editing. Start a fresh chat to avoid previous draft context.

There is no background wake-up or automated check yet.
Run `npm test` for an MCP client and HTTP integration test.
