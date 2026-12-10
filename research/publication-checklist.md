# Publication checklist

The repo is private today and flips public when every row here is checked. Run the rows in order; a row that fails stops the flip.

1. **Exposure scan 0.** The scanner runs over every tracked file's text: no internal addresses, no host or guest names, no internal paths, no user names, no VLAN or cluster detail. Grep the diff for `~`-relative directory references too — the scanner's path rule misses those.
2. **Licence and attribution complete.** `LICENSE` (Apache-2.0, Copyright 2026 Webfold contributors), `NOTICE.md` and `UPSTREAM.md` present; any vendored upstream code carries its own licence file and a row in `UPSTREAM.md`.
3. **No secrets.** Push protection ran on every push (it is on org-wide); the secret scanner is clean over `git log --all -p` (0 hits required).
4. **CI green on main.** Note: a private repository's Actions sit behind the minutes gate — the run history starts when the repo publishes. The last commit before the flip should be pushed, then the flip, then CI watched once.
5. **Docs build.** The blume site builds (`docs-site/`, Node 22.19+) and the OpenAPI reference page renders.
6. **Tag plan.** Public repos are consumed by semver tag: cut `v0.1.0` at the published main AFTER the flip, never before, and never move it afterwards.
7. **Repo metadata.** Description and website fields set; README renders; the docs deployment target (Cloudflare Pages) configured.

## What must NOT be in the public tree (any row fails the flip)

- Internal infrastructure: addresses, hostnames, guest ids, bridges, VLANs, internal tool paths.
- Internal work records: Operately ids are fine; infrastructure detail is not.
- Hedging text: no "not legal advice", no "[confirm]", no placeholders, no empty sections in anything a customer or outsider reads.
- Copyleft code: none ships; upstream Apache/MIT code keeps its licence and attribution.
