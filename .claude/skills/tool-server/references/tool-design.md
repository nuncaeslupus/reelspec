# Tool design

Load when adding, renaming, describing or scoring an MCP tool.

## Contents

- [Choosing the tools](#choosing-the-tools)
- [Names](#names)
- [Descriptions](#descriptions)
- [Schemas and annotations](#schemas-and-annotations)
- [Results and errors](#results-and-errors)
- [Server instructions](#server-instructions)
- [Wrapping a command-line tool](#wrapping-a-command-line-tool)
- [How the quality score is built](#how-the-quality-score-is-built)

## Choosing the tools

Start from what an agent is asked to do, not from the API's endpoints.

- Merge steps that always run together: `schedule_event` rather than
  `list_users`, `list_events` and `create_event`.
- Prefer a search with filters over a list the agent must read through.
- Keep reads and writes apart. A catch-all `api_request` with a `method`
  argument is refused by at least one client directory.
- Cover the lifecycle: something created can be read, changed and removed.
- State between calls travels as an explicit handle: one tool returns
  `basket_id`, later ones take it. The protocol has no session to lean on.

## Names

- `verb_noun`, one case style, ASCII letters, digits, `_`, `-` or `.`. Stay at
  64 characters or fewer: the protocol suggests up to 128, some clients allow 64.
- Add a service prefix (`tracker_search_issues`) when users will run several
  servers with similar tools.
- Name parameters for what they hold: `user_id`, not `user`.

## Descriptions

Write for a new colleague who sees only this text. In this order:

1. What it does, in one sentence with a specific verb and object.
2. When to use it, when not to, and which sibling to use instead.
3. What the caller cannot guess: cost, size of the answer, limits, side effects,
   permissions, what a refusal looks like.
4. How arguments interact, such as one being ignored in some mode.

```text
Bad:  Render a document.
Good: Draw the document as SVG, PNG or text. Use it when the document is ready
      to show; while still fixing errors, `validate_document` returns just the
      verdict. With format `text`, `height` is ignored. Local, writes nothing.
```

- Leave out what the schemas and annotations already say.
- Describe the tool; do not instruct the model. "Always call this first" and
  text about other products get servers rejected as prompt injection.
- Generate lists (allowed values, limits, counts) from the code, so that the
  description cannot drift from it.

## Schemas and annotations

- Describe every parameter with its format and an example value. Use `enum`,
  `minimum`, `maxLength` where a rule exists.
- A tool with no parameters takes `{"type": "object", "additionalProperties": false}`.
- Set `title`, `readOnlyHint` and `openWorldHint` on every tool; on a write also
  `destructiveHint` and `idempotentHint`. Unset, clients assume the worst:
  destructive and open-world. One client directory wants `destructiveHint` on
  reads too, and setting it to false there does no harm.
- `openWorldHint` is true when the tool reaches the internet or outside parties.
  `destructiveHint` is true if any mode or default can cause a permanent loss.
- Annotations are hints. Enforce read-only in the code or the credentials.
- Declare `outputSchema` when the answer is structured, return it as
  `structuredContent`, and repeat it as serialized JSON in a text block for older
  clients. An image or free text needs no output schema.
- Check what the SDK generated. A function that returns a string often gets a
  schema with one text field, `result`, which tells the caller nothing. Return a
  typed object, or say in the description what the text holds.
- Return the tools in the same order every time; clients cache the list.

## Results and errors

- Return what the next step needs: names over opaque ids, no unused fields.
- Bound every answer. Paginate, filter or truncate, and say how to narrow the
  request. One popular client cuts tool answers at 25,000 tokens by default.
- Offer a concise and a detailed form when the difference is large.
- Report a fixable failure as a result with `isError: true`: what was wrong,
  where, and a valid example. Keep one error shape across tools.
- Report every problem at once, up to a cap, and say how many were left out.
- Catch unexpected exceptions too, as a short internal error with no traceback.
- Keep protocol errors for an unknown tool or a malformed request.

## Server instructions

The optional `instructions` text reaches the model with the tool list. Use it for
what no single description can hold: the order tools are used in, limits they
share, how to page through results. Keep it short and factual. Leave out what the
descriptions say, praise of the product, a persona, and any safety rule the code
should enforce, since a client may ignore it.

## Wrapping a command-line tool

A server that forwards to an existing CLI inherits text and habits meant for a
person at a terminal:

- **Values become options.** An argument such as `--help` or `--output=x` is
  parsed as a flag, even in an argument list. Put `--` before positional values,
  pass options as `--name=value`, or call the function behind the command.
- **`0` disappears.** A helper that skips "empty" options also skips `0`; test
  for `None` alone.
- **Errors name flags the caller cannot see.** Turn "the following arguments are
  required: --t" into the tool's own parameter name, and drop the usage text.
- **Descriptions cite the command** instead of saying what comes back. The agent
  has no terminal; use the space for when to call the tool.

## How the quality score is built

Glama's Tool Definition Quality Score is open source (`tdqs`, specification 1.2).
A model scores each tool from 1 to 5:

| Dimension | Weight | What earns a 5 |
|---|---|---|
| Purpose clarity | 25% | specific verb and object, distinct from siblings |
| Usage guidelines | 20% | when, when not, and the named alternative |
| Behavioural transparency | 20% | facts beyond the annotations; contradicting them scores 1 |
| Parameter semantics | 15% | meaning beyond the schema; a fully described schema alone gives 3 |
| Conciseness | 10% | every sentence needed, the key one first |
| Completeness | 10% | enough for the tool's complexity |

The tool set gets four equally weighted scores: tools distinct, naming
consistent, count fitting (3 to 15), and no gaps in coverage.

- Descriptions = 60% of the average tool + 40% of the **worst** tool.
- Overall = 70% descriptions + 30% tool set.
- A is 3.5 or more, B is 3, C is 2, D is 1.

So fix the weakest tool first. `tdqs score` gives the full score but needs a
model endpoint; `tdqs lint` checks only the mechanical part.
