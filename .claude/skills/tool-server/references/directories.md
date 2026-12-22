# Directories

Load before the first listing, when writing the registry job, or when claiming a
listing. These sites change often: open the linked page before relying on a step.

## Contents

- [Which ones](#which-ones)
- [Official MCP Registry](#official-mcp-registry)
- [Glama](#glama)
- [mcprush](#mcprush)
- [AI client directories](#ai-client-directories)
- [Others](#others)

## Which ones

| Directory | Suits | Badge |
|---|---|---|
| Official MCP Registry | every server; others read from it | none |
| Glama | open-source servers that start with no credentials | score |
| mcprush | npm, PyPI or GitHub packages | score |
| Claude, ChatGPT, Cursor | users of that client; mostly remote servers | none found |
| Docker MCP Catalog | servers with a Dockerfile and a permissive licence | none found |

Recommend in this order, and stop where the effort outweighs the audience:

- **Local, open source**: official registry, Glama, mcprush. Then Docker's
  catalog if there is an image, and a Claude or Cursor plugin that contains the
  server; ChatGPT does not take local servers.
- **Remote, for your own service**: official registry, then the Claude and
  ChatGPT directories, where the users already are. Glama lists hosted endpoints
  as connectors.
- **Private or internal**: none. Share the configuration with the team instead.

## Official MCP Registry

Publish here first: other directories copy from it. It is in preview, so check
formats at `modelcontextprotocol.io/registry`.

`server.json` holds the name (`io.github.OWNER/yourproject`), a description of at
most 100 characters, the version, and the packages. The registry proves that the
package is yours by finding that name inside the **published** package:

| Package | Where the name goes |
|---|---|
| PyPI, NuGet | `mcp-name: io.github.OWNER/yourproject` in the README; an HTML comment works |
| Cargo | the same line as visible text; crates.io strips comments |
| npm | `"mcpName"` in `package.json` |
| Docker | `LABEL io.modelcontextprotocol.server.name="..."` |
| MCPB | no marker; the URL contains `mcp`, and `fileSha256` is set |

Put nothing directly after the name, not even a full stop, or it does not match.

- A published version is final: a correction needs a new version number. Use an
  exact semantic version, since ranges (`^1.2`, `1.x`) are refused and
  `1.2.3-1` sorts before `1.2.3`.
- `packages` and `remotes` can both be present. A remote must be publicly
  reachable; use `streamable-http`, as SSE is deprecated.
- Listing proves ownership, not quality. Other directories copy it about hourly.

Publish from CI after the package upload. OIDC needs no secret for `io.github.*`
names. Pin the publisher and check its hash, since it runs with that identity:

```yaml
  mcp-registry:
    needs: [publish]
    runs-on: ubuntu-latest
    permissions:
      id-token: write
      contents: read
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - env:
          VERSION: <release tag>
          SHA256: <hash of that release's file>
        run: |
          curl -fsSLo p.tgz "https://github.com/modelcontextprotocol/registry/releases/download/${VERSION}/mcp-publisher_linux_amd64.tar.gz"
          echo "${SHA256}  p.tgz" | sha256sum -c -
          tar xzf p.tgz mcp-publisher
      - run: ./mcp-publisher login github-oidc
      - run: ./mcp-publisher publish
```

Add a test that each package version in `server.json` equals the package's. The
outer version may differ, for a release that changes only the listing. "Package
validation failed" means that the package is not up yet or lacks the marker.

## Glama

Look for an existing listing first: Glama often imports a public repository by
itself. Its scoring method is at `glama.ai/mcp/methodology`.

1. Commit `glama.json` naming the maintainers' GitHub logins:
   `{"$schema": "https://glama.ai/mcp/schemas/server.json", "maintainers": ["OWNER"]}`.
2. Owner: claim the server from the listing's **Admin** tab, signed in with GitHub.
3. Owner: in `/admin/dockerfile`, fill in the build steps and the start command,
   press **Deploy**, then **Make Release** once the test passes. Glama writes its
   own Dockerfile from this form; the repository's one is a reference.
4. Read the scores on the listing's main page, fix, release, deploy again.

The start command must launch a local stdio server; a URL is refused. The build
has no database or secrets, so the server must list its tools without them. A
failed build removes the server from search.

```markdown
[![yourproject MCP server](https://glama.ai/mcp/servers/OWNER/REPO/badges/score.svg)](https://glama.ai/mcp/servers/OWNER/REPO)
```

## mcprush

The badge shows a security grade, not description quality
(`mcprush.com/docs`): 0 to 100, where A is 90 or more, B 80, C 70, D 60. An open-source
checker scans the published package and source for hidden characters, text that
steers the model, risky combinations of abilities, vulnerable dependencies and
embedded secrets. One confirmed critical finding caps the grade at F.

1. Search for the server. If it is there, use **Claim this server**; otherwise
   create a listing. The two give different tokens.
2. Prove ownership, for instance with `.well-known/mcprush.com-claim.txt` on the
   default branch. Remove the file once the approval email arrives.
3. Copy the badge from **Get badge**. It uses the listing's id, so it survives a
   rename.
4. After a fix, ask for a rescan under **Manage → Security**, once a day.

A person reviews each new listing, with a 48-hour target. A description that tells
the model to do more than the tool does is rejected with no appeal.

## AI client directories

All three review what they list. Claude and ChatGPT want the same groundwork:
truthful hints on every tool, a privacy policy, a support contact, public
documentation, and a test account that works without a second factor.

| Client | Takes | Particular to it |
|---|---|---|
| Claude (`claude.com/docs/connectors/building`) | a remote HTTPS server as a connector; a local server inside a plugin, from a GitHub repository | `title` and hints on every tool, names up to 64 characters, OAuth 2.0 when login is needed, three example prompts. Desktop extension (`.mcpb`) listings are deprecated |
| ChatGPT and Codex (`developers.openai.com/plugins`) | a public HTTPS server; local ones do not qualify | all three of `readOnlyHint`, `destructiveHint` and `openWorldHint` with a reason for each, verified publisher identity, five positive and three negative test cases |
| Cursor (`cursor.com/marketplace/publish`) | a plugin in a public repository with `mcp.json` | open source, no binaries, secrets as declared variables; every update is reviewed again |

Common refusals: reviewers cannot log in; a hint contradicts what the tool does;
an answer carries user data, ids or debug fields that the privacy policy does not
mention; a test case fails.

## Others

- **GitHub MCP Registry** (`github.com/mcp`): curated. The server must be in the
  official registry first; later versions then follow by themselves.
- **Docker MCP Catalog** (`github.com/docker/mcp-registry`): a pull request with
  `server.yaml`, reviewed by Docker. GPL licences are not accepted. Add
  `tools.json` if the server cannot list tools unconfigured.
- **PulseMCP**: submissions and listing changes are paused. It asks authors to
  publish to the official registry, which it reads.
- **mcp.so**: the submission form asks for a one-time payment. Paying is the
  owner's decision; look for an existing listing first.
- **Smithery**: no longer hosts or accepts servers; it shows a curated set.
