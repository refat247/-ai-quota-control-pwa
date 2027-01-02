# AI Quota Control PWA

**Version:** 3.8.0 · **Status:** Curated static quick links on Dates tab (owner-approved Feature Freeze exception on branch; latest live main: 3.7.1). 3.8.0 adds a by-default collapsed `Quick links & resources` card on the Dates tab with 3 groups of static HTTPS links (provider usage & billing pages for Claude, Codex, Gemini, Grok, Antigravity and OpenRouter; public resets & status pages; and free credits & pricing references), with zero network requests and no storage/schema changes. 3.7.1 stopped Quick Update chip taps and touch sheet opens from popping up the Android keyboard over Reset/Save, surfaced expiring-soon stale pools inside `Use first now` with 1-tap `Update`, and strengthened Under-use amber badge contrast. 3.7.0 adds a native calendar/clock date picker, `Resets in h m` helper, `±1h`/`±1d` nudge chips, Plan date presets, side-by-side Remaining/Used with 1-tap `%` chips and `Just reset (0% + next)`, deduplicated Quick Update header with `Paste text` jump, Home `Use first now` alignment/model visibility, compact topbar, bottom-nav scroll-bleed veil, and underscore wrapping on Plans. 3.4.0 added the Use-before board; 3.4.1 adds a visible version chip, a one-time update notice and the 13 Dec 2026 Home clarity fixes; 3.4.2 stops ended-access plans and reset-passed readings from looking current; 3.5.0 adds "Use first now" at the top of Home; 3.6.0 makes every tab read headline first (plan + big % left, one meaning-coloured chip, time left, muted detail); 3.6.1 makes one pool wear the same chip on every surface; 3.6.2 clarifies plan/quota deletion UX, adds a linked-quotas shortcut in Plan details, keeps the provider sheet open after quota deletion, and enforces the shared GitHub Pages guard on dialog deletes; 3.6.3 hardens import/usage type validation, pre-confirm entry guards, safe error messages, base CSP, 44px touch targets, `contentinfo` landmark placement, focus ring contrast, and OCR SW offline navigation. Shared GitHub Pages import/edit HOLD.

A mobile-first manual AI quota tracker. Not a provider API, automatic quota update, paid subscription sync, or alert service.

**First-use order:** create a Plan (subscription) before adding a quota. When none exist, Quotas → Add guides the user to create a Plan and resumes the quota form after the Plan is saved. This does not change the JSON data schema.

## Batch A mobile Home UX (v3.1.0 review candidate)

Home search/clear and filters (All, Pinned, Reset ≤24h, Overdue, Weekly, 5-hour); independent provider pinning and Quick/Comfortable display density; safe provider quick actions (single pool edit, multiple pool details, zero-pool Add). UI preferences use a separate optional local key `ai-quota-ui-preferences-v1`, and are **not included in private JSON backup**; no provider quota schema or main key `ai-quota-control-center-v1` changes. Browser storage can fail; preferences then apply for this session only, and the interface discloses this. No background notifications or provider API sync.

Real Android/iPhone owner acceptance and a verified independent JSON backup are separate post-release safety checks for the already-deployed v3.2.0; they remain unverified. Do not reinstall or clear browser data to test them.

## Paste usage text (unreleased, local branch `feat/paste-usage-import`)

Quotas has a collapsible **Paste usage text** card. Paste the text of Claude Code `/usage` or Codex `/status`, tap **Preview changes**, check the table (pool, old -> new used %, old -> new reset) and tap **Confirm & save**. Cancel or leaving it changes nothing. "Left/remaining" percentages are converted to used; a percentage with no used/left word is skipped, never guessed. A row that matches no pool or several pools must be assigned (or skipped) by you, and two rows cannot target the same pool. Resets are applied only when they can be read as Asia/Dhaka time. After saving, the app re-reads localStorage to verify the values.

**More providers.** Gemini, Antigravity and Grok layouts are also understood (Provider list in the preview). "Current usage" (Gemini) has no stated window, so you must pick its pool yourself; "% of total" (Grok) is read as used and flagged; Antigravity rows carry their group ("Gemini Models · Weekly limit"). Verified only on text in the layout of three phone screenshots (the test values are synthetic, not the screenshots' numbers) plus on-device OCR of those same screenshots; no other layouts and no Android run of the Preview.

**Full resets list.** A "Usage limit resets" list (for example "Full reset (Weekly + 5 hr)", "Expires Dec 3, 2:15 AM GMT+6") is also read. Since 3.4.0 it can go straight into the account's **Full reset inventory** (`subs[].fullResets`, see the Use-before board section below). With the inventory option off, the older path still works: after you pick a pool it is saved as one line in that pool's note (your other note text is kept, quota numbers are not changed). Expiries in another timezone, or without a date, are left out. Verified only on synthetic text and one desktop screenshot layout (Codex/ChatGPT); Claude's own layout of this list has not been seen.

This is **manual paste, not provider API sync**: no network request, token or login is involved. The parser is tested on synthetic samples and the layouts of the Claude desktop Usage page and the ChatGPT/Codex Usage & billing page, filled with synthetic values; it is **unverified against raw Claude Code `/usage` and Codex CLI `/status` output**, and a weekly reset with a time but no date is not applied; a vendor format change can make it skip rows or refuse text (it fails closed). Real-device Android acceptance and independent review are still pending.

## Privacy rule

The original GitHub Pages project URL `https://refat247.github.io/-ai-quota-control-pwa/` shares its browser **origin** with any sibling Pages project on `https://refat247.github.io`. Browser `localStorage` is not isolated by path. v3.0.1 **blocks file and paste JSON import on that known shared origin**. Do not enter private account details manually on the old host either. There is no evidence of past compromise.

The application shell contains no private subscription JSON, owner emails, usage values or billing records. **Never publish private export data** to GitHub, Firebase Hosting, CI logs, screenshots, issues, or public bug reports. Encrypted storage is *not* implemented. Browser data can be erased by clearing site data or switching devices.

## Firebase Hosting (Spark): existing dedicated deployment and recovery guidance

Firebase **Hosting** (not **App Hosting**) serves the dedicated app at `https://ai-quota-e7258.web.app/` (project `ai-quota-e7258`; deployed only after owner Production approval). Browser quota data remains local to that exact origin; Firebase Hosting does not hold the private dataset. The following manual steps are a recovery/reference procedure, not a request to recreate an already-deployed site. Do **not** confuse `*.firebaseapp.com` default auth domain with server-side secure private storage: data remains in browser `localStorage` on the hostname you actually open.

**Owner steps after release approval, before real data:**

1. Create a **separate Firebase project** at https://console.firebase.google.com/, choose **Spark** (no card). Use a globally unique project/site ID. As of 15 Oct 2026, a default Hosting site may need to be created when initializing Hosting.
2. From the approved checkout, run `npm run build:hosting`. It copies ONLY these five files into `dist/`: `index.html`, `sw.js`, `manifest.webmanifest`, `icon-192.png`, `icon-512.png`. This avoids accidentally serving repository tests, logs and private JSON.
3. Authenticate Firebase CLI **locally/Cloud Shell as the owner**: `firebase login`; then `firebase init hosting` or `firebase use --add`, select the specific existing project and confirm `dist` as public directory. **Do not override** the included `firebase.json` or `dist/` whitelist. If `firebase init` prompts to overwrite files, decline and inspect settings.
4. Deploy with `firebase deploy --only hosting --project YOUR_PROJECT_ID`. **Replace the placeholder**; project/site availability must be checked in your own console. The existing GitHub-to-Firebase workflow uses an explicit Production environment approval and must be separately authorized for an exact merged SHA. Do not deploy this Draft PR #18.
5. Confirm the published URL is the dedicated `https://SITE_ID.web.app/`, not any `github.io` path. Open it in Chrome and test with **synthetic** data first.
6. Only after an independent privacy review and Android acceptance, optionally import the private JSON using **Backup → file import or Paste JSON**. If replacing records, export existing backup first. Pasted text is cleared after import attempt; Android clipboard history might retain it.

For day-to-day use: use the same HTTPS hostname in non-incognito Chrome. Quota edits save locally with read-back verification and no new HTML download. This does **not** synchronize across devices. Export private JSON backup periodically and store it privately.

## Browser acceptance gates

On synthetic fixtures: (a) 6 plans / 17 quota pools / 6 milestones import, (b) editor uses Save changes, (c) invalid Grok 5-hour import rejected, (d) 42% edit remains after reopening *the same origin*, (e) failed localStorage writes do not claim Saved automatically, (f) offline install/update on actual Android Chrome and 320px/390px layout (separate checks).

## Tests / Release

What "done" means and what blocks a release: [docs/QUALITY_RUBRIC.md](docs/QUALITY_RUBRIC.md).
Instructions for AI agents: [AGENTS.md](AGENTS.md).
Lifecycle stage (Feature Freeze left for 3.6.0 by owner decision, 14 Dec 2026), sustainability & retirement policy: [docs/LIFECYCLE.md](docs/LIFECYCLE.md).
Owner architecture decisions (D7, D8): [docs/adr/0001-owner-decisions-d7-d8.md](docs/adr/0001-owner-decisions-d7-d8.md).
PR checklist: [.github/PULL_REQUEST_TEMPLATE.md](.github/PULL_REQUEST_TEMPLATE.md).

```bash
npm test
npm run build:hosting
python tests/browser_smoke.py
python tests/use_before_smoke.py <evidence folder outside the repository>
```

`tests/browser_smoke.py` requires Python Playwright and Chromium. It exercises local HTTP browser functionality; **passing it is not a physical Android Chrome test**. The GitHub Actions workflow runs smoke checks on a PR. Existing GitHub Pages main is not changed until owner-controlled merge.

SemVer: v3.0.1 is a compatible bugfix/UX repair to v3.0.0; original JSON schema and localStorage key retained. **Independent review and owner merge remain separate.**

KOS canonical ID: `CROSS-SUBSCRIPTION-AI-ROUTING`.

## v3.2.0 compact glance and color legend (historical released implementation)

Quick Home shows a separate textual used-percentage chip for **each** tracked model; never average different models or accounts. Color threshold (manual used %, not API status): green less than 75%; amber 75–89%; red 90–100%; grey for Unknown. A passed reset timestamp is a reminder to verify provider UI, NOT proof of automatic refill. Subscription decision labels (Keep/Trial/Cancel) are separate. Filters use a 2-row layout, success-only storage status is compact and upcoming decision details are collapsed. Comfortable view retains the original detailed window cells, per-model details, Grok 5h N/A and quick editing. Main quota JSON key/schema, backup/import and optional separate UI preferences are unchanged.


## v3.3.0 visual cockpit (Draft PR — not deployed)

Mobile Home now shows three compact date metrics and a two-column provider grid with individual circular model-used meters, rather than six tall provider forms. Tap a provider for **every** model and quick update. Quotas starts with provider shortcuts; the original 17-card detailed list remains available only when explicitly chosen. Plans uses compact status tiles and opens original detail/edit/delete controls in a second-level dialog. Dates prioritizes the next three events, Today/Next 3/7 days/All, with all and past events accessible on demand. Backup/recovery and original quota JSON are unchanged. Colors pair with actual text: below 75% used green, 75–89% amber, 90%+ red, Unknown grey; 0 remains 0. All model percentages are independent and manual, never API-synced or averaged. Synthetic CI and Android acceptance are separate gates. No production merge or Firebase deployment is authorized by this draft.


## v3.3.1 — A109 independent UI/UX audit repair candidate

Claude Opus 5.5's v3.3.0 visual review verdict: ACCEPT_WITH_FIXES, 70/100. UI repairs: highest-used per-model rings first (never average, never mutate stored order), named model rings, hidden max, readable circular indicators and compact header; Quotas worst-meter provider shortcuts and compact searchable full rows; Backup Export as primary, Import as replace-all secondary, first-run guidance; browser back closes overlays, Quick Save restores provider context; inline form validation and +5h/+1d/+7d reset shortcuts. Existing original JSON schema, localStorage key, reset semantics, F1 recovery and 5-file Hosting allowlist unchanged. All development review and real Android acceptance are separate. Do not merge or deploy without scoped owner authorizations.

## Use-before board, Full reset inventory and credit pools (v3.4.0, local branch `feat/use-before-board`)

Home has a **Use-before board**: every active quota pool, unused Full reset, credit pool and Claude Duet window, soonest deadline first. Each row shows what is left, the deadline in Dhaka time and one state: `UNDER-USE RISK` (a large share is likely to go unused before the reset or expiry), `OVER-USE RISK` (ahead of pace, at or near the limit), `OK`, or `STALE` (usage unknown, reading older than 24 hours, 5 hours for 5-hour pools, or the recorded date has passed). Weekly and custom pools show a pace estimate: elapsed = 1 − time left / window, projected = used / elapsed, and the percentage per day that would use the rest. 5-hour pools only show how old the reading is. Estimates come from your saved readings; the provider screen is always the truth.

The provider detail sheet adds a **Full reset inventory** (type, expiry, Unused / Used / Expired, add, edit, mark used, delete) with a "value of pressing now" check that shows the numbers for two conditions only: blocked (≥90% used) and at least 24 hours before the natural weekly reset. **Paste usage text** can now also add a "Usage limit resets" list to that account's inventory; resets already listed are skipped and nothing is removed. The sheet also adds **Credit & free pools** for USD credit or request allowances, an optional minimum-balance condition, an optional rolling window that starts at first use, and an end date.

Storage (owner decision, 12 Dec 2026): the new data are **optional fields inside the main JSON** (`subs[].fullResets`, `subs[].creditPools`), following the `subs[].duet` precedent. The key `ai-quota-control-center-v1` and all existing fields are unchanged; data without the new fields loads, saves and exports as before, and older backups import unchanged. Invalid inventory or credit entries stop an import before anything is replaced. No network request, provider sync or background notification was added. Tested on synthetic data only (`npm test`, `python tests/use_before_smoke.py <evidence-dir>` after `npm run build:hosting`); real Android Chrome and independent review are NOT RUN.
