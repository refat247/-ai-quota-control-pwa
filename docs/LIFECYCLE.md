# Software Lifecycle, Sustainability and Safe Retirement

- **Product:** AI Quota Control PWA (`index.html`, `sw.js`, `manifest.webmanifest`)
- **Current Lifecycle Stage (post-3.5.0):** **Feature Freeze** (owner decision, 14 Dec 2026)
- **Hosting:** Firebase Hosting (`ai-quota-e7258`), 5 public-safe static assets only (`dist/`)
- **Data Store:** Browser-local `localStorage` key `ai-quota-control-center-v1` (no backend, no cloud sync)

## 1. Current Stage Policy — Feature Freeze

After v3.5.0 ("Use first now") merges to `main`:

- **Allowed:** Critical bug fixes (P0/P1), data-safety/backup integrity fixes, security or CI dependency patches, and documentation maintenance.
- **Not allowed by default:** New features, UI redesigns, or new provider parsers unless the owner explicitly approves leaving Feature Freeze.
- **Why:** The app satisfies its core mobile goal (see which quota to use first, tap straight to that pool, never show stale balances). Freezing features prevents endless review iterations and regressions.

## 2. Sustainability Assessment

| Dimension | Current State |
|---|---|
| **Active use** | Single-owner daily mobile PWA; zero server maintenance cost (Firebase Spark static hosting). |
| **Dependencies** | Zero runtime npm dependencies in `index.html`; dev/CI uses Node + Python Playwright only. |
| **Security & privacy** | Static client-side shell; no API keys, no user auth, no network sync, strict 5-file `dist/` allowlist. |
| **Data portability** | Full JSON export/import built into Backup tab; plain human-readable JSON schema. |

## 3. Regular Review Checklist (Quarterly or Before Any Change)

- [ ] **CI & tooling:** `.github/workflows/verify.yml`, Node, and Playwright versions still run cleanly; Dependabot alerts reviewed.
- [ ] **Hosting & domain:** Firebase Hosting site (`ai-quota-e7258.web.app`) still serves the expected version and HTTPS certificate.
- [ ] **Backup & recovery:** Owner has a recent exported private JSON backup stored safely outside the browser.
- [ ] **Stage check:** Confirm whether the app should stay in **Feature Freeze**, move to **Maintain (security-only)**, or **Retire**.

## 4. Safe Retirement / Archival Checklist (If Retired Later)

If the owner decides to retire this app:

1. **Export final data:** Export the final private JSON backup from the live browser and verify the file opens and parses cleanly.
2. **Freeze & tag:** Tag the final commit in Git (`git tag final-archive-vX.Y.Z`) and note the retirement date in `README.md`.
3. **Disable hosting / workflows:** Disable Firebase Hosting deployment workflows and take down or archive the Hosting site if no longer needed.
4. **Archive repo:** Mark the GitHub repository read-only (archived) and keep a local offline copy of `dist/` if historical viewing is ever desired.
