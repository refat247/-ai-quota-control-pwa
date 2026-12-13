# AI Quota Control PWA: instructions for AI agents

Read this before working in this repository. Claude Code, Codex, Gemini and other agents follow the same file.

## What this is

An offline single-file PWA (`index.html` with `sw.js` and `manifest.webmanifest`) that tracks AI subscription
quotas on the owner's phone. Data stays in the browser's localStorage under the key `ai-quota-control-center-v1`.
Live site: Firebase Hosting, released from `main` by the `firebase-hosting-release` workflow after a manual
Production approval.

## Before you change anything

1. Read `docs/QUALITY_RUBRIC.md`. It defines the invariants, the Definition of Done and what blocks a release.
2. Work on a branch made from the current `origin/main`. Record the base SHA.
3. Write down the frozen acceptance (one positive and one negative example) before editing.

## Commands

Run from the repository root. Browser tests need Playwright for Python; locally they can use installed Chrome.

```
npm test
npm run build:hosting
python tests/browser_smoke.py
python tests/use_before_smoke.py <evidence folder OUTSIDE the repository>
```

- `build:hosting` must run before the two Python smoke tests (they serve `dist/`).
- On Windows without Playwright's bundled browser:
  `CHROME_PATH="C:/Program Files/Google/Chrome/Application/chrome.exe"`.
- CI (`.github/workflows/verify.yml`) runs the same four commands on every pull request.

## Never

- Change the storage key or the stored data format without an owner decision.
- Use real data, private backups or real screenshots in tests or prompts. Synthetic data only.
- Add network requests, analytics or provider sync.
- Push, open or merge a pull request, approve a Production deployment, or change git config, unless the owner has
  said yes to that exact step. Each step needs its own yes.
- Change owner decisions D7 (pace table) or D8 (5-hour pools outside pace) on your own.

## Reviewers

An independent reviewer works on a copy of the exact commit (for example `git archive <sha>`), judges against
`docs/QUALITY_RUBRIC.md` and the frozen acceptance, and returns a report only: no edits, pushes or writes to any
record.
