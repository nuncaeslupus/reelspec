---
name: tool-server
description: Designs, audits and publishes MCP servers — tool names, descriptions, schemas, errors, security, server.json, and the MCP Registry, Glama and mcprush listings with their badges. Use when the user builds an MCP server, or wants one listed or scored higher. Not for README layout (showcase) or the PyPI release (pypi-release).
argument-hint: "design|audit|publish [server command]"
user-invocable: true
metadata:
  section: publish
---

# tool-server

Gets an MCP server that an agent uses correctly, then gets it listed and scored.
The order matters: directories score the tool definitions of a published
version, so every description fixed after publishing costs another release.

CANARY: tool-server-loaded-2026-12-22-44224a64-a3d54c38a50ae542

## When to load

Load to design a new server, to review an existing one, or to answer a
directory's complaint about it. The README's layout and badge row belong to the
`showcase` skill, the package upload to `pypi-release`.

## Step 1 — Design the tools

Load [tool design](references/tool-design.md) when adding, renaming or
describing a tool. The decisions that are costly to change later:

- **Follow tasks, not endpoints.** Aim for three to fifteen tools, each with a
  purpose no sibling shares. Include the tool an agent needs to discover valid
  input (an example, a schema, a list of allowed values); reviewers count its
  absence as a gap.
- **Name tools `verb_noun`** in one style: `render_document`, not `render`.
  Settle them before the first release, because a rename breaks callers.
- **Separate reads from writes**, and set `readOnlyHint` on every tool and
  `destructiveHint` on each write.
- **Answer bad input with a tool result** that has `isError: true` and says what
  to change.
  A protocol error rarely reaches the model.

Load [security](references/security.md) when a tool takes a path, a URL, a
command or a query, holds state between calls, or is served over HTTP.

## Step 2 — Audit

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/audit_mcp_server.py" --command "yourproject-mcp" --repo-path .
```

Starting the server runs its code with this session's access, so for a project
that is not the user's own, read the code first or audit a saved answer instead.

The script lists the server's tools without calling any, and checks the
packaging. Fix each `GAP` line; decide on each `NOTE` line. Use
`--input tools.json` for a saved `tools/list` answer (a remote server), leave
`--repo-path` out to skip packaging, and see "Keep it checked in CI" below for the gate.

Then run the open-source linter behind Glama's score, which needs no key:

```bash
uvx tdqs@0.1.0 lint --command "yourproject-mcp"
```

### What the scripts cannot see

- **Descriptions against behaviour.** Read each one beside its code. Score it
  with the rubric in tool design; the lowest-scoring tool weighs most.
- **Failure paths.** Call every tool with a missing field, a wrong type, an
  unknown value, an oversized input, a value that starts with `-`, and a path to
  a file it has no business reading. Each answers with `isError: true`, a
  bounded message that quotes neither the file nor the whole input, and no
  traceback. Keep these calls as tests.
- **Edge values that are valid.** Pass `0`, `false` and an empty string where
  the schema allows them. Code that tests for "not given" often drops them.
- **Answer size.** Call each reading tool with its defaults and measure the
  answer. One over about 25,000 tokens is cut by a popular client, and a whole
  schema or catalogue passes that easily.
- **Output schemas.** Check real results against each declared `outputSchema`;
  the protocol requires them to conform.
- **Protocol conformance**, for an HTTP server: `npx
  @modelcontextprotocol/conformance server --url http://localhost:3000/mcp`. For
  any transport, MCP Inspector shows what a client receives.
- **Real use.** Give an agent a few multi-step tasks with only this server and
  read the transcript. Wrong tool chosen: fix the purpose. Invalid arguments:
  fix the parameter text or add an example value.

### Keep it checked in CI

Add the audit to the project's CI in the same change that creates or fixes the
server, so that a new tool without a description fails the pull request. When
the user asked only for a report, propose the step instead.

```yaml
      - name: Audit the MCP server
        run: >-
          python3 .claude/skills/tool-server/scripts/audit_mcp_server.py
          --command "yourproject-mcp" --fail-on-gaps
```

- Put it in the job that already installs the package with its MCP extra, and
  start the server the way that job runs things, such as `uv run yourproject-mcp`.
  The script needs Python 3.11 or later and nothing else.
- Use the script's real path. When the skill comes from a plugin and the file is
  not in the repository, copy it into the project's own scripts folder.
- Add `--repo-path .` once `server.json` exists; before that it only reports that
  the project is not published.
- Run the same command locally first and fix what it reports. For a gap the
  project keeps on purpose, such as a name that callers already use, add
  `--accept "tool naming"` with a comment that says why. It covers the whole
  check, for later tools too, so accept as little as possible.

## Step 3 — Publish

Load [directories](references/directories.md) before the first listing, when
adding a registry job, or when claiming a listing. In order:

1. **Package release**, for a server that ships as a package, with the ownership
   marker already in it. The registry reads the marker from the published
   package, so look for it there and not only in the source. A remote-only
   server skips this: its endpoint has to be up instead.
2. **Official MCP Registry**: `server.json` and a CI job, after the package
   upload if there is one. Other directories read from it, so it comes first.
3. **The directories that suit the server**: recommend a short list from the
   "Which ones" table and let the user choose. Glama comes first for an
   open-source server that runs locally.
4. **Badges**, only once the listing is live; hand the row to `showcase`.

Re-run Step 2 with `--repo-path .` until it reports no gaps, then release.

### Steps only the owner can take

List these for the user with the link and what to enter, and carry on with the
rest: creating directory accounts, claiming a listing, pressing Glama's
**Deploy** and **Make Release**, setting up trusted publishing, accepting a
directory's terms, paying for a listing.

When the session has tools for the user's browser, offer to do the claiming,
form filling and builds there, and start after a yes. Open the site, look for an
existing listing, fill in the form, then show what will be sent and ask before
each submission. Signing in, creating an account, accepting terms and paying
stay with the user. Without browser tools, the list above is the handover.

## Step 4 — Answer a directory's review

Fix what the review names, in the definition or the code, and release again.

| Complaint | Fix |
|---|---|
| Names inconsistent or vague | one `verb_noun` pattern across the set |
| No way to discover valid input | add a tool returning an example or the schema |
| Two tools overlap | say in both when to use the other, or merge them |
| Parameters stuck at the baseline | add format, an example value, and how arguments interact |
| Behaviour thin | add cost, limits, side effects and what a refusal looks like |
| Too long | drop what the schema, annotations or output schema already say |
| Tools not detected | the directory's build failed; read its build log first |
| Security finding | fix the code; if it is a false positive, tell the directory |

Do not reword a description only to get past a scanner. The text is what agents
act on, and one that hides a capability is worse than a low grade.

## Gotchas

- **Directories open, close and move.** Open the live page before promising a
  listing; a search result or cached copy may describe a route that has closed.
- **A log line on stdout breaks a stdio server.** The client parses stdout as
  JSON-RPC, so send logs to stderr; the audit names the offending line.
- **The registry entry runs the package's own command.** `uvx yourproject`
  finds only a script named like the package, so an extra script such as
  `yourproject-mcp` needs a subcommand (`yourproject mcp`) or `--from`.
- **An optional dependency hides the server.** When MCP support is an extra,
  `server.json` needs `--from 'yourproject[mcp]'` in `runtimeArguments`, or the
  server dies on import for everyone who installs from the registry.
- **A claim token belongs to one flow.** A directory that already imported the
  server issues a different token under "claim" than under "new listing". Look
  for an existing listing first, or the check fails with a valid-looking file.
- **A GitHub release is not a Glama release.** Its "no release" warning stays
  until a build made in its own admin page is released there.
