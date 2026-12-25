# Security policy

## Reporting a vulnerability

Please **do not open a public issue** for a security problem.

Report it privately through GitHub instead:
[Report a vulnerability](https://github.com/nuncaeslupus/reelspec/security/advisories/new)
(the repository's **Security** tab → **Report a vulnerability**).

Include what you found, how to reproduce it, and what an attacker could do with
it. You will get an acknowledgement, and a fix or a decision, as soon as the
maintainer can look at it. This is a personal project maintained in spare time,
so there is no guaranteed response window.

## Supported versions

Only the latest release receives security fixes.

## What reelspec trusts

- **A storyboard is data.** Its text is drawn as text. HTML and SVG in it are drawn in a
  browser page that runs no script from them, loads no file or address, and has no network.
  It reads only files in its own folder, in the project's `media/` folder and in saved styles.
- **A project's look is data too**: themes, palettes and the other parts are read as plain YAML.
- **A plugin is code.** One listed in a project's `reelspec.toml` runs with your rights, so it
  runs only after you say so once for that folder, with `reelspec trust`. The list is kept in
  your home folder (`~/.reelspec/trusted.json`). `REELSPEC_TRUST=1` trusts every project: use it
  only where all projects are yours. A plugin you installed as a package always runs.
- **Resolvers** (`from:` in a storyboard's `vars`) may ask the network for public numbers and
  read `REELSPEC_*` environment variables, no others.
- **Fonts** that a look names may be downloaded, unless you pass `--offline`.
- **`reelspec capture`** stays on the site that its steps file names; that page loads what it
  loads in any browser.
- The browser runs in its own sandbox where the computer allows it. As root, and in most
  containers, it cannot.
