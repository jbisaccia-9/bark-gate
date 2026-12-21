# Security policy

## Reporting a vulnerability

Please don't put exploit details, keys, or private recordings in a public issue.
Use **Report a vulnerability** on this repository's *Security* tab. If that
button isn't available, open an issue that only says you have a security report,
and the maintainer will arrange a private channel.

Only the latest commit on `main` is supported.

## What bark-gate protects

- **Clip metadata.** Live providers only ever receive a metadata-stripped copy
  or extracted keyframes, never the original file.
- **Secrets.** Keys come from environment variables and are redacted from
  packets, logs, and errors. `scripts/prepush_guard.sh` scans every commit
  before a push and again in CI.
- **File access.** Web and MCP reads are jailed to authorized folders.
- **Remote URLs.** Only public addresses are fetched, and every redirect is
  re-checked.
- **The local web UI.** It binds to localhost and refuses requests from other
  websites.

## Known limits

- The web UI has no login. Don't bind it to a public interface.
- Original uploads stay in the gitignored `uploads/` folder with their metadata
  until you delete them.
- Stripping removes container metadata and data tracks. It can't remove what is
  visible or audible in the clip itself.
- A hostname is checked and then looked up again when it is fetched, so a DNS
  server that changes its answer in between could get past the address check.
  `yt-dlp` also makes its own requests. Set `BARKGATE_ALLOWED_URL_HOSTS` to the
  few sites you use.
