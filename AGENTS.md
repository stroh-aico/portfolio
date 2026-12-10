# portfolio

Camden's personal site: a static Astro build with a Playwright smoke test, hosted on Cloudflare
Pages (D166). Shared worker rules live in harness-config `AGENTS.md`; these are the repo-specific ones.

## Your task is the issue's contract
Edit only its `allowed_paths`, meet every `acceptance` line, and leave `out_of_scope` alone. If the
contract is wrong, say so in the PR; don't work around it.

## Checks
Before review, paste the real output of `npm ci`, `npm run build`, `npm run check` (once they exist).

## Code rules
- No form, no cookie, no stored visitor data (D161). No third-party request.
- No secret, token or deploy key in code, tests or config (D171).
- No new runtime dependency unless a contract lists `package.json`.

## Merging
`test`, `gitleaks` and `human-gate` must pass, and every PR gets a cross-vendor review. Changes to
`.github/`, `AGENTS.md` or `CODEOWNERS` are merged by Camden only. No auto-merge (D945).
