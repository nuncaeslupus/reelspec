# Security

Load when a tool takes a path, URL, command or query, keeps state between calls,
or is served over HTTP. Arguments come from a model that may have read hostile
text, so treat each one as an attacker's.

## Every server

- Validate every argument in the code, not only in the schema.
- **Paths**: accept a name inside one configured folder, resolve it, and check
  that it is still inside. Refuse a missing file and a forbidden one with the
  same message, so that a caller cannot map the disk. A parser's error must not
  quote the file: "invalid document" with the text of a password file is a leak.
- **Commands and queries**: pass an argument list, never a shell string, with
  `--` before positional values so that none is read as an option; use bound
  parameters. For read-only access use read-only credentials.
- **URLs**: allow-list hosts, and check the resolved address on every redirect.
- **Limits**: cap input length, output size, image dimensions and run time, and
  name the limit in the refusal. A small document can ask for a huge picture.
- **Secrets**: read them from the environment; keep them out of logs, errors and
  results.
- **Fetched text** may carry instructions. Return the fields needed, as data.
- Release with provenance or checksums, and pin the CI tools that publish.

## Local servers

Use stdio, which only the client that started it can reach. If HTTP is needed,
bind to localhost, require a token, and check `Origin` and `Host`.

## Remote servers

- Accept only tokens issued for this server, and check them on every request.
  Never pass a client's token on to another API.
- A handle such as `basket_id` is a name, not a permission: make it random, let
  it expire, and tie it to the user in the token.
- Ask for the narrowest scopes, and more only when a tool needs them.
- Rate-limit calls and set timeouts.
- A proxy with one shared OAuth client id needs its own consent page per client.
  Read the protocol's security best practices before building one.
