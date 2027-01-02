# Software Lifecycle, Sustainability and Safe Retirement

- **Product:** AI Quota Control PWA (`index.html`, `sw.js`, `manifest.webmanifest`)
- **Current Lifecycle Stage:** **Feature Freeze** (bug, safety, security and docs fixes only; v3.6.3 hardening candidate on branch).
- **Hosting & Build Packages:** Firebase Hosting (`ai-quota-e7258`):
  - **Manual static package (`npm run build:hosting` → `dist/`, `firebase.json`):** 5 public-safe static assets only (`index.html`, `sw.js`, `manifest.webmanifest`, `icon-192.png`, `icon-512.png`), zero external network requests (`requestPublicResets=null`).
  - **Production release package (`npm run build:ocr-preview -- --production` → `dist-ocr/`, `firebase.ocr-live.json`, deployed by `.github/workflows/firebase-hosting-release.yml`):** Adds pinned on-device Tesseract.js OCR assets and the owner-approved opt-in `Refresh announcements` button on the Dates tab (`GET https://si-resets.com/api/v1/trackers`, user-clicked only, `credentials:'omit'`, `referrerPolicy:'no-referrer'`, no user quota data sent).
- **Data Store:** Browser-local `localStorage` key `ai-quota-control-center-v1` (no backend, no cloud sync). Cross-tab writes in `v3.6.3` are serialized via browser Web Locks (`navigator.locks.request`, fail-closed read-only when unavailable). **Owner-accepted rollout boundary:** during the one-time upgrade from `v3.6.2` (which predates Web Locks) to `v3.6.3`, already-open `v3.6.2` tabs do not acquire Web Locks; the Service Worker deliberately does not force-navigate open tabs on activation so unsaved editor drafts are never discarded—users should reload any pre-upgrade open tabs once after updating. All `v3.6.3 ↔ v3.6.3` tabs are strictly serialized.

## 0. Stage log

| Date | Decision | Scope |
|---|---|---|
| 14 Dec 2026 | Feature Freeze after 3.5.0 (owner) | Bug, safety, security and docs fixes only |
| 14 Dec 2026, 17:22 Dhaka | Owner approved leaving Feature Freeze ("Yes to both") | 3.6.0 only: headline-first visual hierarchy on all tabs (mockup https://claude.ai/artifact/YBFcm2ZJAQ2fSTdUXL7Pk3) and review 3 F-1 focus fix. No data format change. |
| 29–30 Dec 2026 | Feature Freeze hardening (v3.6.3 branch, owner-directed bugfix) | M1–M8 + K9.2 R1–R8 audit fixes (strict usage/import/meta/boolean validation, fail-closed Web Locks read-only policy, action-start snapshot & async ownership across editor/paste/OCR/dialogs, legacy `renewDay`/`cycleHours` backup compatibility, base CSP, 44px touch targets, explicit placeholder contrast, footer landmark outside `<main>`, focus contrast & preservation, single canonical SW HTML precache, populated baseline→candidate SW upgrade test). Owner-approved baseline exceptions/boundaries documented: (1) opt-in manual `si-resets.com` announcements fetch in `dist-ocr/`; (2) one-time `v3.6.2 → v3.6.3` mixed-version open-tab rollout limitation (no forced tab reload on SW activation). No data format change. |
| 30 Dec 2026, 19:58 Dhaka | Owner approved temporary Feature Freeze exception (`v3.7.0`, Packs A+B+C) | Mobile UX ergonomics only: native calendar/clock picker + `Resets in h m` helper + `±1h`/`±1d` nudge chips + Plan date presets + side-by-side Remaining/Used with 1-tap `%` chips & `Just reset (0% + next)` + deduplicated Quick Update header + `Paste text` jump + Home `Use first now` alignment & model label + compact topbar + bottom-nav scroll-bleed veil + underscore wrapping on Plans. No storage key or data format change. |
| 30–31 Dec 2026 | Owner approved bounded mobile UX bug-fix release (`v3.7.1`, PR #50) | Real-device Android (`moto g85 5G`) & Codex CLI audit fixes: stop touch Quick Update & chip taps from popping up the soft keyboard, surface expiring-soon (`<=48h`) stale pools inside `Use first now` with 1-tap `Update`, add 1-tap `Still XX% · confirm now` (resetting on subsequent `%` edits), raise Under-use amber contrast (`7.42:1` AAA), add direct `Update` on `Check before starting`, compact duplicate `Next weekly reset`, 2-col mobile `Quotas` & `Custom` grids, `Plans` live `Access ended`/`Access ends`/`Planned cancel` truth parity, opaque sticky `.form-actions`, `Backup` `<details>` chevrons, sheet scroll reset, section-scoped focus restoration, and truthful save toast/dialog status. No storage key or data format change. |
| 2 Jan 2027 | Owner approved Feature Freeze exception (`v3.8.0`, Option B1) | Curated static quick links (`Quick links & resources`, default collapsed `<details>`) on the `Dates` tab below `Public reset announcements`: 3 groups of 13 static HTTPS links (provider usage & billing, resets & status, free credits & pricing) refined with Claude CLI and Codex CLI workflow audits. Zero network requests, no CSP change, no storage key or data format change. |

## 1. Stage Policy — Feature Freeze (default between approved releases)

After v3.5.0 ("Use first now") merges to `main`:

- **Allowed:** Critical bug fixes (P0/P1), data-safety/backup integrity fixes, security or CI dependency patches, and documentation maintenance.
- **Not allowed by default:** New features, UI redesigns, or new provider parsers unless the owner explicitly approves leaving Feature Freeze.
- **Why:** The app satisfies its core mobile goal (see which quota to use first, tap straight to that pool, never show stale balances). Freezing features prevents endless review iterations and regressions.

## 2. Sustainability Assessment

| Dimension | Current State |
|---|---|
| **Active use** | Single-owner daily mobile PWA; zero server maintenance cost (Firebase Spark static hosting). |
| **Dependencies** | Zero runtime npm dependencies in `index.html`; dev/CI uses Node + Python Playwright only. |
| **Security & privacy** | Static client-side shell; no API keys, no user auth, no automatic network sync, strict 5-file manual `dist/` allowlist and manifest-verified `dist-ocr/` production build (with owner-approved opt-in manual `si-resets.com` announcements button). |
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
