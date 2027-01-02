# Changelog

Quota Control history from the original offline HTML through PR #34 and Option 1 PWA Polish. Pull request numbers distinguish updates that shared the same app version. Merged work and offline milestones are listed without inferring separate Firebase deployments.

## [3.8.0] · Curated quick links on Dates tab (2 Jan 2027)

Owner-approved Feature Freeze exception (Option B1, zero network requests, no storage key or data format change):
- **Quick links & resources card (`Dates` tab):** Added a by-default collapsed `<details>` card below `Public reset announcements` (and before `More dates`) with 3 groups of static HTTPS links (`target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer"`):
  - **Provider usage & billing:** Claude usage, Codex usage & billing, Gemini app usage, Grok usage & limits (help), Antigravity quotas (docs), OpenRouter credits.
  - **Resets & status:** SI Resets (public announcements), Claude status (`status.claude.com`), OpenAI status, Google Workspace status (Gemini), xAI / Grok status.
  - **Free credits & pricing:** AI Credits (free & API credits), Artificial Analysis leaderboard.
- **Safety, focus & ergonomics:** Memory-only open/closed state (`quickLinksOpen`) preserved across `render()` without touching `localStorage`; multi-account + internet disclosure text; `>= 44px` single-column tap targets with `overflow-wrap: anywhere` and `0` horizontal overflow at `320px`/`390px`; base CSP (`connect-src 'self'`) unchanged.

## [3.7.1] · Android keyboard focus, expiring-stale prompt & Home polish (30 Dec 2026)

Bounded mobile UX bug-fix pack (no storage key or data format change):
- **Android keyboard focus fix:** Stopped Quick Update chip taps (`-10%`/`+10%`, `100%–0%`, `Still XX% · confirm now`, `Just reset`, date shift/nudge/Month-end/Clear/`Set time`) from calling `input.focus()`, and focused `#sheetTitle` (`tabindex="-1"`) when opening Quick Update on touch (`pointer: coarse`) devices so the Android soft keyboard no longer pops up and covers `Reset` and `Save changes`.
- **Expiring-soon stale pool prompt in `Use first now`:** Pools with `STALE / Old reading` whose upcoming reset or verified access end is within 48 hours now surface in a compact `Expiring soon · check balance` strip inside `Use first now` with a 1-tap `Update` button.
- **1-tap `Still XX% · confirm now` in Quick Update:** Lets the owner refresh a stale reading's timestamp when the balance has not changed, without typing a number or triggering the keyboard, while keeping date-only `D02` staleness guards intact.
- **Stronger Under-use amber badge:** Raised Under-use chip contrast (`#7C2D00` on `#FFE0B2` with `#D96B00` border, 7.42:1 WCAG AAA) while keeping it clearly distinct from Red `At limit` / `Over-use`.
- **Home scan & confirmation polish:** Added a direct 1-tap `Update` button on `Check before starting`, compacted `Next weekly reset` when it duplicates `Use first now` #1, arranged 2+ Custom pools in a 2-column grid on account cards, muted/compacted `Access ended` cards on Home, and added a brief `Saved` toast after committing edits.
- **Cross-tab real-phone polish (`Plans`, `Quotas`, `Backup` & Sheet):** Fixed `Plans` tiles to show verified `Access ended` / `Access ends` / `Planned cancel` dates instead of contradicting Home with `Unknown renewal` or `Nd left`, switched mobile `Quotas` provider shortcuts from 3 cramped columns to 2 readable columns, masked the bottom of sticky `.form-actions` so scrolled fields never peek underneath `Cancel / Save changes`, and added `▾ / ▴` disclosure chevrons to `Backup` `<details>` headings.

## [3.7.0] · 1-tap date/time & mobile UX (30 Dec 2026)

Owner-approved mobile UX ergonomics update (no storage key or data format change):
- **Pack A (1-tap Date & Time):** Paired every `date-text` input with a native `📅` calendar/clock picker (`datetime-local` / `date`, 2-way synced with `YYYY-MM-DD HH:MM`), added a `Resets in [h] [m]` helper in Quick Update, added `-1h`/`+1h`/`-1d`/`+1d`/`Clear` nudge chips, and added `+7d`/`+14d`/`+30d`/`Month end` presets on Plan dates.
- **Pack B (1-screen Quick Update):** Placed `Remaining % (left)` and `Used %` side-by-side, added 1-tap `-10%`/`+10%` nudge and `100%`/`75%`/`50%`/`25%`/`0% left` chips plus a `Just reset (0% + next)` shortcut, kept `Reset and verification` open by default, deduplicated repeated plan prefixes in the Quick Update title, removed boilerplate hint text on Quick Update, and added a `Paste text` jump next to `Scan screenshot`.
- **Pack C (Home, Header, Nav & Plans polish):** Pinned `% left` cleanly on the top-right of `Use first now` rows with a direct 1-tap `Update` button and surfaced model names for multi-pool plans, compacted the mobile topbar (`localClock` + sleek `v3.7.0` pill side-by-side), added a bottom scroll-bleed veil behind the floating nav bar, and added `<wbr>` underscore wrapping on Plans tiles.

## [3.6.3] · M1–M8 & R1–R8 hardening (29 Dec 2026)

Bounded safety, security, validation, and accessibility bug-fix pack (no storage key or data format change):
- **R2/R6 (D-01):** `validDataset()`, `quotaUsed()`, and `ubUsed()` now reject non-string/non-number `used` values (such as `false`, `true`, `[]`, `[50]`) instead of coercing them to `0%`/`1%`/`50%`, reject array `meta` and non-string milestone titles, and enforce non-empty plan names and valid `renewDay` (1–31 or blank) on import.
- **R7/R3 (D-02):** Centralized `guardWriteEntry()` runs before file/paste parsing, `confirm()`, or state mutation on `doAction('reset')`, `data-copy` (Duplicate), `pasteImport`, `#filePicker`, and `importDataset()`, blocking `recoveryRequired`, `sharedGitHubOrigin`, and stale tabs (`!storeIsCurrent()`) upfront without premature prompts or false `STORAGE WARNING` flips.
- **R8 (D-03):** Paste/file JSON import errors and OCR failures now return fixed approved messages instead of echoing raw `JSON.parse` / third-party exception snippets.
- **M3 (D-04):** Added a strict offline `<meta http-equiv="Content-Security-Policy">` to base `index.html` (swapped cleanly for the OCR CSP by `scripts/build-ocr-preview.cjs`) and matching `Content-Security-Policy` response headers (`object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`) to `firebase.json` and `firebase.ocr-live.json`.
- **M6/M7 (D-05, D-06, D-07):** Raised `#versionChip`, mobile `.btn.sm`, and `.card.help details>summary` (including Backup release history) to `>= 44px` hit targets; moved `<footer>` outside `<main>` to expose the `contentinfo` landmark; strengthened `:focus-visible` outline contrast from `#8b9afa` to `#064552`; added `word-spacing: 0.10em` for comfortable Bangla legibility.
- **M4/M8 (D-08):** Added offline `request.mode === 'navigate'` fallback to `./index.html` in `ocr-preview/ocr-sw.js` and updated `docs/LIFECYCLE.md` and `README.md` to v3.6.3 / Feature Freeze.

- **R1–R8 & I3/I5 (D01–D09):** Unified `validRenewDay()` and `validRevision()` across editor, load, `monthly()`, and import while keeping older backups with optional milestone titles importable; serialized cross-tab writes via Web Locks (`commitLocked` / `navigator.locks`) with commit-time stale check inside the lock; hardened `#filePicker` async ownership (`cancel`/empty selection invalidation, owner-only clear, post-await guard before parse); wrapped `ocr-bridge.js`/`ocr-ui.js` open/save errors and row-indexed projection interval alerts without raw text echo; scoped `ocr-preview/ocr-sw.js` navigate fallback to the app document only; kept `#navigation` button nodes intact on tab switch to preserve keyboard focus (I5); raised base `.btn` minimum height to `44px` including the Read-only recovery screen.

- **F01–F11 hardening (Round-3):** Scoped both `sw.js` and `ocr-preview/ocr-sw.js` navigate caching/fallback to the app document (`'./'` / `'./index.html'`); added expected-snapshot verification inside `commitCore()` so same-tab queued writes cannot overwrite each other; added lock-time ownership checks for `#filePicker` and `submitEditor`; enforced `MAX_SAFE_INTEGER` revision bounds and final-candidate validation in `save()`; kept strict `renewDay` in the editor while staying compatible with legacy finite integer strings (`1–31`) on load/import; validated optional string fields (`emails`, `memo`, etc.) in `validDataset()`; labelled stale readings as `Last saved` in `Next weekly reset` and weekly priority rows; restored focus on Quotas/Dates mode toggles; isolated lock failures from JSON parse errors; and moved guards ahead of textarea clearing / `FormData` creation.

- **D01–D10 final hardening:** Enforced fail-closed read-only policy when `navigator.locks` is unavailable; added lock-time ownership tokens for OCR save, pasted-usage save, and pre-`popstate` editor close; wrapped `MAX_SAFE_INTEGER` revision cleanly so any valid revision imports, edits, exports, and restores; canonicalized legacy `renewDay` values inside the Plan editor; unified reading provenance/freshness checks across board, `Check before starting`, weekly tiles, and live-refreshing detailed Quotas list; bounded `cycleHours` (`1/60..8760`) to prevent `nextReset()` `RangeError`; guarded `Paste usage text` Preview on shared/recovery/unsupported origins and removed raw timezone/text echoes; added focus restoration for content `data-tab` shortcuts and direct editor close; disambiguated blank-account weekly rows with `planAccountText()`; and raised `.usage-paste summary` to `44px`.

- **Round-5 hardening (D01–D16):** Captured action-start `baseSnapshot` before overlay/confirm/dialog mutations (`commitLocked(next, stillOwned, snap)`) so queued same-tab overlay writes cannot overwrite newer saves (`D01`); invalidated queued Paste Usage and Editor saves on any preview target/form input change (`D02`); preserved legacy `cycleHours` (`<=876000`) backup round-trip compatibility on load/import while keeping strict `1/60..8760` in the editor (`D03`); validated optional boolean flags (`verified`, `endDateVerified`, `project`) and `meta` string fields (`updated`, `version`, `schema`, `owner`, `changedAtISO`) with strict `=== true` rendering/projection (`D04`, `D05`); suppressed board `pace` estimates on stale quota readings (`D06`); gated OCR review open/choices on write eligibility and invalidated OCR save tokens on screenshot change or confirm withdrawal, wrapping `worker.terminate()` teardown errors safely (`D07`, `D10`); enforced `!stableStorage` and stale-tab guards before Paste Usage parsing and Backup import (`D08`) while skipping auxiliary `localStorage` probes/writes in no-lock read-only mode (`D09`); removed duplicate `./index.html` SW precache alias in `sw.js` (`D12`); fixed Home filter chip `44px` CSS specificity, Plans duplicate-account labels (`D13`), Paste Usage focus preservation via `replaceKeepingFocus`, per-plan `hxRowKey` disambiguation, actual OCR opener focus return (`D14`), and explicit `6.40:1` `::placeholder` contrast (`D15`); documented manual `dist/` vs production `dist-ocr/` (including owner-approved opt-in `si-resets.com` manual announcements feed) in `docs/LIFECYCLE.md` and added a populated baseline-to-candidate SW upgrade test in `tests/use_before_smoke.py` (`D11`, `D16`).

- **Round-6 hardening (D01–D20):** Kept `si-public-resets-v1` in memory only during read-only / no-lock mode (`D01`); separated write failure from post-write read-back uncertainty so `save()`/`commitLocked()` never claim prior records are unchanged after `setItem` succeeded (`D02`); unified load and import validation for legacy `cycleHours` and calendar dates (`D03`), allowed Quick Update to preserve untouched legacy `cycleHours` (`D04`), and trimmed whitespace-only `renewDay` to blank in the Plan editor (`D05`); suppressed `Near limit`/`At limit` current warnings on stale `Last saved` readings (`D06`), cleared stale `usageReading` when a reset-only edit advances a passed reset to a new window (`D07`), and capped Home KPI & provider sheet reset display at verified access end (`D08`); invalidated pending Paste Usage / Duplicate ownership on tab change (`D09`), enforced `guardWriteEntry` on `edit()` and `isCurrent()` before OCR scan/save (`D10`), merged `HOME_PREF_STORE` field-by-field under a Web Lock (`D11`), and skipped/uniquified `storageProbe()` on shared/recovery origins (`D12`); disambiguated duplicate blank-email accounts and pools in OCR (`D13`) and terminated any active OCR worker immediately on screenshot change or close (`D14`); raised `.sheet-close` to `44×44px` (`D15`), always labelled multiple same-window Home pools (`D16`), returned focus to Paste Usage disclosure on Cancel (`D17`), linked `#cockpitDialog` via `aria-labelledby="cockpitDialogTitle"` (`D18`), raised `#filePicker` UTF-8 limit to `16 MB` for large Unicode/Bangla exports (`D19`), and upgraded `run_sw_upgrade_smoke` to seed exact baseline commit `b9210e6b4a83d2716704ebffac91f1a5b18660f2` before upgrading to exact candidate `dist/` (`D20`).

- **Round-7 hardening (D01–D17):** Bound file/paste import and nested dialog save ownership to `tabSeq` + active tab so switching away from Backup or closing/navigating cancels pending replacements and stale dialog reopens (`D01`, `D11`); guarded `importDateError()` against `null`/non-object rows (`D02`); kept SW update check in pending state on 4s timeout while `installing` (`D03`); surfaced `Unknown` reset eligibility when relevant usage readings are blank/stale (`D04`); aligned fresh weekly 95% Home badge with Board evaluator (`OK` chip + muted near-limit hint when on pace, preserving D7/D8, `D05`); preserved exact timestamp and ceiling minute display in `nextReset()` for fractional cycles (`D06`); preserved missing/unknown legacy Plan `status` in the editor select (`D07`); guarded stale Paste provider reparse and scoped OCR launch before closing Quick Update (`D08`); skipped `LAST_SEEN_VERSION_KEY` writes during recovery (`D09`); propagated `unverified` read-back status to Paste Usage/OCR and wrapped OCR `isCurrent()` storage errors safely (`D10`); replaced `ubDayState()`'s 1,440-minute loop with an exact O(1) critical-point evaluator (`D12`); added pre-decode PNG/JPEG/WebP header dimension verification in OCR (`D13`); disambiguated duplicate Custom pools on Home (`D14`), raised announcement source links to `44×44px` (`D15`), restored focus after detailed-list Delete (`D16`), and aligned CI/release workflows to smoke-test the exact `--production` OCR bundle (`D17`).

- **Round-8 hardening (D01–D12):** Rejected `validity.badInput` on numeric editor controls before `FormData` serialization so malformed numbers never wipe saved `used`/`cycleHours`/`renewDay` (`D01`); allowed empty-Home `Import backup` via entry-bound `#filePicker` ownership and cleared `input.value` immediately on selection (`D02`); bound Duplicate (`data-copy`) ownership to `editorOpenSeq` so opening an editor cancels pending duplicates (`D03`); cleared stale `usageReading` whenever a passed reset is cleared or changed without re-confirming usage (`D04`); enforced board reading-freshness rules in `weeklyPriority()` (`D05`); marked cancelled plans as `Last saved` with unverified-end qualifiers in Provider sheets and Home tiles (`D06`); restored focus via `restoreDialogOpener()` when cancelling an editor opened from a Provider sheet (`D07`); added account disambiguation (`acct`) to Dates renewal and quota-reset rows (`D08`); refreshed Dates upcoming/past summary, list, and counts on live clock ticks (`D09`); upgraded OCR dimension precheck to bounded multi-marker JPEG scanning across the full file and fail-closed rejection when dimensions cannot be verified (`D10`); and verified exact Service Worker precache asset sets plus expected `--revision` `BUILD_REVISION` SHA in `scripts/verify-ocr-hosting.cjs` and CI/release workflows (`D11`, `D12`).

- **Round-9 hardening (F01–F08):** Parsed full signed numeric percentages in Paste Usage (`upPercent`) to reject `1000%`/`-5%` and preserved sub-tenth storage precision (`99.999%` stays `< 100%`, `F01`); validated hour/minute bounds in `upMake` and rejected trailing garbage in relative `resets in ...` clauses (`F02`); bound nested dialog async saves (`resetToggle`, `deleteNested`, `delete`) to `editorOpenSeq` + `!overlayMode && !editor` so pending writes cannot hijack a newly opened sheet (`F03`); restored opener focus via `restoreDialogOpener()` after Provider-sheet **Pin** (`F04`); added `poolDisambigSuffix()` scope/ordinal labels to Provider-sheet rows, Update/Delete accessible names, and Paste target pickers (`F05`); refreshed public-reset `· cached` status text on Dates live ticks (`F06`); ran `guardWriteEntry('edit')` before closing the overlay on Provider-sheet Update/Edit/Add actions (`F07`); and switched `statusNames` lookups to `Object.hasOwn()` with `old` tone for unknown legacy statuses (`F08`).

- **Round-10 systemic hardening (D02–D12 & D01 boundary):** Canonicalized padded/whitespace `used`/`cycleHours` on editor display and `otherPercent()` so Quick Update date-only edits preserve valid legacy `used` and blank stays blank (`D02`); invalidated abandoned `#filePicker` launches on tab navigation even after returning to Backup (`D03`); bound Paste Usage confirm ownership to `tab==='quotas' && cockpitQuotaMode==='grid'` and incremented `usageSeq` on detailed-list switch (`D04`); marked `ubResetValue()` `blockedUnknown` whenever any relevant pool lacks a fresh reading and none is ≥90% (`D05`); isolated post-commit `render()` errors in `save()`/`commitCore()` so verified storage writes never report `lock_failed`/unchanged (`D06`); scoped `sw.js` cache reads to current `CACHE` and wrapped navigation `cache.put()` in `event.waitUntil()` (`D07`); unified same-scope duplicate pool ordinal disambiguation across Home, Provider sheet, Paste picker, and OCR picker (`D08`); updated `offline`/`online` listeners to refresh status text only while preserving focused announcement links on full refreshes (`D09`); raised `.form-select` minimum height to `44px` (`D10`); preserved `v3.6.3` in generated Production OCR `<title>` and verified it in `verify-ocr-hosting.cjs` (`D11`); built `dist/` before `browser_smoke.py` in CI and served/read `dist/` in `browser_smoke.py` (`D12`); and documented the owner-accepted one-time `v3.6.2 → v3.6.3` mixed-version open-tab rollout boundary in `docs/LIFECYCLE.md` (`D01`).

- **Final polish (F01–F09):** Evaluated date-only verified access ends across both earliest and latest day bounds in `ubResetValue()` so ambiguous 24h thresholds return `Unknown` (`F01`); serialized `si-public-resets-v1` and `ai-quota-last-seen-version` writes under Web Locks with tab-ownership and timestamp-freshness guards (`F02`); incremented `fileImportSeq` on new picker launch so a second Import cancels pending file reads (`F03`); hardened `supportsDuet()`/`isGrokProvider()` against non-string providers and wrapped `importDataset()` validation in a safe error boundary (`F04`); used exact `nextReset().ms` for access-end cutoffs, sorting, and countdowns (`F05`); used `quotaUsed()` in cancelled-plan linked quota history (`F06`); applied `poolDisambigSuffix()` to detailed Quotas list headings and Update accessible names (`F07`); preserved `#cancelledPlans` disclosure open state across `render()` with visible fallback in `restoreDialogOpener()` (`F08`); and skipped unchanged `textContent` writes on live ticks while scoping the OCR `MutationObserver` to `#appview` and `#sheetFields` (`F09`).

## [3.6.2] · Clearer plan deletion (26 Dec 2026)

Small UX and guard bug-fix pack from the 26 Dec 2026 independent audit:
- Deleting a plan with linked quotas now reports the exact count and both options ("Reassign or delete the N linked quota(s) first.") in both the plan dialog and legacy list view.
- Active plan dialogs show a "Linked quotas · N" section with a "Manage linked quotas" button that opens that plan's provider sheet directly.
- Deleting a quota inside the provider sheet now keeps the provider sheet open so multiple linked quotas can be removed in one visit, while still restoring focus to the opener when the sheet closes (`data-open-plan` in `FOCUS_KEYS` + fallback in `restoreDialogOpener`).
- Added the `sharedGitHubOrigin` and `recoveryRequired` guards to `#cockpitDialog` and `#appview` delete handlers before `confirm()`.

## [3.6.1] · Same chip everywhere (14 Dec 2026)

Independent review of 3.6.0 (frozen criterion (b), invariant I2, P1) found one pool wearing two meanings:
- A 5-hour pool with 75% left and its reset in 2 minutes was amber "Use now · resets soon" on the Use first card, teal
  "OK" on the board (owner decision D8) and had no chip on the Home list. The card now follows the board badge:
  teal "OK · resets soon", and the Home list shows the same chip. D8 is unchanged.
- Wording (P3): a pool whose access ends before its reset says "before access ends", not "at reset".
- No change to the storage key or data format.

## [3.6.0] · Headline first (14 Dec 2026)

Owner feedback after 3.5.0 (14 Dec 2026): important things should read like a headline with the main text under it,
on every tab. The owner approved leaving Feature Freeze for this release (see docs/LIFECYCLE.md).
- One hierarchy everywhere: headline (plan name + big "% left") → one meaning-coded chip → main line (time left) →
  muted detail (cadence, model, account, date). Applied to Use first now, Next weekly reset, Quota by account, the
  weekly list, the Use-before board, Quotas tiles, Plans tiles and Dates rows.
- Chip colours carry meaning: amber = use now / under-use risk, red = at limit / over-use, teal = OK, grey = old
  reading / last saved / unknown. Home list pools and Quotas tiles take their chip from the same board evaluation,
  so a pool reads the same everywhere (I2). The state words on the board are unchanged.
- The account email is no longer part of the headline on Home, the board or Dates; it sits in the muted detail line.
- Review 3 F-1 (I5, P2): live sections now match rows by key (their focus key or `data-row-key`), not by position.
  When another pool's reset reorders the board, a focused row keeps its node and gets no new focus event.
- No change to the storage key, the data format, D7 or D8; no new network request.

## [3.5.0] · Use first now (13 Dec 2026)

From the 13 Dec 2026 goal-only UX audit (F2, F4, F6, F7) and the backlog (ring pool name):
- F2: "Use first now" at the top of Home lists up to 3 quota pools that still have balance and an upcoming reset or
  access end, soonest first. It uses the Use-before board's own rows (stale, at-limit and ended pools left out) and
  refreshes on the live tick.
- F4: a 5-hour pool with 25% or more left and its reset within 60 minutes says "Resets soon · N% unused unless used
  now" on the card and the board. The badge is unchanged (owner decision D8: 5-hour pools are outside pace).
- F6: tapping a Use-first or board row opens the provider sheet focused and highlighted on that pool's Update.
- F7: an active plan with no quota shows "Next step: add a quota" on Home; its button opens the quota editor set to
  that plan.
- Quotas tiles name the pool their ring shows ("Ring: model · window"); the ring's ranking is unchanged.
- Independent review 1 (10 findings) fixed before release: Home sections, the Use-before board and the Quotas grid
  refresh on the tick even while focused, and keep focus on the same item (or the section heading when it has gone);
  credit, Duet and full-reset board rows open their own item; the card shows the account; a date-only reset never
  says "Resets soon"; the ring label keeps the pool's saved name; long decimals and long plan names no longer overflow.
- Independent review 2 (6 findings) and a builder self-audit against docs/QUALITY_RUBRIC.md v1.0 fixed: live sections
  update in place, so a focused control keeps focus with no repeated focus event; a heading just before a section
  takes focus when its item goes; the board's Show all keeps focus; every row kind is highlighted in the sheet (a Duet
  window focuses its own reading); no raw "&lt;" in sheet text, Home reasons or accessible names; plans with one name
  and no account name read "Account 1/2" on every screen; long names wrap inside sheets.

## [3.4.2] · Truthful balances (13 Dec 2026)

Fixes from the 13 Dec 2026 goal-only UX audit of live 3.4.1 (F1, F3, F5):
- F1: a plan whose verified access end has passed is marked "Access ended" on its Home tile, sorted after active
  plans, and its pools read "Last saved" with "Access ended · history only". Dates no longer lists a quota reset that
  falls after a plan's verified access end. The Home summary leaves ended plans out.
- F3: the Home summary (next reset, expected renewal, past resets) is refreshed on the live tick, so it agrees with the
  Use-before board when a reset passes while Home is open.
- F5: the provider sheet and the quota list label a reading whose reset passed (or that is old, undated or from an
  ended plan) as "Last saved", with a grey ring, using the same rule as Home; an open sheet updates on the tick.

## [3.4.1] · Clearer Home and visible version (13 Dec 2026)

- The app version is shown at the top of every page (tap it for Build version and release history); after an update,
  a one-time notice says "Updated to v3.4.1 · See what's new". The last version seen is kept in a UI key apart from
  the quota data.
- The in-app What's new now lists the 13 Dec 2026 changes that shipped under the 3.4.0 label (PRs #37–#39), below.
- Release rule, checked in CI: package.json, VERSION, page title, footer, top-bar chip, update notice, bootstrap data
  version, shell cache name, README and the first What's new entry must all name the same version.

## [3.4.0] · Use-before board (released 13 Dec 2026, PR #37)

- Backlog and heading fixes (13 Dec 2026, owner request): usage of only spaces reads as unknown everywhere (not 0%);
  custom pools get a full-size row on the Home tile; a Home tile's accessible name lists each pool's state, and "All
  models" is 44 px tall on desktop; an open provider sheet updates its reset lines on the live tick; section headings
  are larger with an accent bar; "Public reset announcements" is collapsed by default (Show / Hide).
- Glance audit fixes (13 Dec 2026, owner request, after release): the Home "use first" list is titled "Weekly quotas", as it
  covers weekly quotas only; a Home percentage whose reset passed, whose reading time is unknown or that is too old is
  marked "Last saved"; the board shows UNKNOWN (not STALE) for usage never entered and counts it separately; an estimate
  over 100% adds "may run out before reset"; a pool at its limit shows "At limit" instead of a spend rate.

- Home Use-before board: all active pools, unused Full resets, credit pools and Claude Duet windows in deadline order, with UNDER-USE RISK / OVER-USE RISK / OK / STALE and a pace estimate for weekly and custom windows.
- Provider sheet: Full reset inventory (add, edit, mark used, delete, value-of-pressing-now numbers) and Credit & free pools (USD or request allowance, minimum balance, rolling window from first use, end date).
- Paste usage text can add the "Usage limit resets" list to the account inventory; already-listed resets are skipped.
- Independent review fixes: verified access end caps pace and deadlines; 24-hour rolling caps no longer flagged early; a passed reset is STALE even with a later expiry; balance below the minimum is not OK; `<0.01%` shows correctly; same-expiry resets are counted separately and the 60-entry limit is reported; the reset value check ignores passed readings and uses the blocked pool's reset; Mark used, Delete and Paste confirm refuse to overwrite another tab's save; board refresh keeps keyboard focus; clear messages for the 60/30 limits and date-only first use.
- Second independent review fixes: paced credit pools and Claude Duet are capped by the verified access end and by the pool's own expiry; Claude Duet readings now carry an optional `recordedAt` and turn STALE after 24 hours (older Duet records without it show "Reading time unknown" until saved again); the reset-value check ignores stale or undated readings, uses the 5-hour reset when only a 5-hour pool is blocked, and stops at the access end; $0 balances are not flagged and positive balances expiring within 48 hours are; a passed reset is never masked by a later access end; date-only access ends compare by end of day; imported credit pools need a first-use time; over-use is not flagged from a tiny reading in the first 10% of a window; every editor save, Duplicate and Delete refuse to overwrite another tab's newer save; pasted resets never go to a cancelled account; a blank account choice stays blank; the inventory checkbox is a 44px touch target.
- Third independent review redesign: one evaluation decides a credit pool's or Duet window's state, deadline and pace for both the Home board and the provider sheet, so they always agree; a date without a time counts until the end of that Dhaka day for sorting, caps and the 48-hour checks; a pool whose own end date has passed leaves the board and shows "Ended" in the sheet; the 48-hour rule no longer overrides a pace estimate; reading time changes only when an amount changes or you tick "I checked these amounts on the provider screen just now" (Claude Duet keeps an optional `recordedAt` per window; the earlier shared one is still read); every save, import and clear-all checks at write time that no other tab saved meanwhile and never overwrites a damaged stored copy; the reset check says No once access has ended and names the 5-hour reset when that is the blocked pool; the estimate always shows %/day, also for paced credit pools and Duet; a cancelled account's pool is not offered for the reset note line; an exact on-pace reading is not flagged.
- Fourth independent review fixes: the provider sheet now shows credit pools and Claude Duet windows with the Home board's own rows and wording (state, deadline, estimate, reading age), so the two can no longer disagree; ended pools and plans whose access has ended stay in the sheet as history with their past end date; an estimate capped by a pool's own end date says "by expiry", not "by access end"; a pool with 40% or more left and a reset or access end within 48 hours is UNDER-USE RISK even when pace cannot be worked out (reset without a time, custom window without a length); the reset check only counts blocks the unused resets can clear and says No when less than 24 hours of verified access are left; Paste usage says how many resets past the first 20 were not read; at the limit the estimate stays visible; editing a credit pool, Full reset or Duet credit keeps fields this version does not know (owner decision 12 Dec 2026).
- Fifth independent review fixes: a 24-hour window that has just started is OK, not UNDER-USE; a passed credit or Duet reset shows its own past date (not "No upcoming date" or a later access end) and sorts with passed rows; a cancelled plan's pools show as history ("Plan cancelled") and its resets get no pressing-now advice; the reset check says when access ends if that is why the answer is No, and a 5-hour-only reset needs 1 hour before the natural 5-hour reset instead of 24 hours; the Claude Duet card shows its status lines on separate lines; the board's Show all button is a 44px touch target; the Duet smoke test checks the per-window reading times.
- Sixth independent review fixes (owner rule, 13 Dec 2026): UNDER-USE now compares the share left with the share of the window's time left whenever the usable end (reset, or an earlier access end or expiry) is within 48h, for every capped window and any window too early for a trusted projection: 40%+ left and at least 25 points above the time left is UNDER-USE, the same from the first minute on; a pace that would use it all is never UNDER-USE. An open provider or plan sheet refreshes its pool status with the board. The reset check judges the reset that would be pressed (a 5-hour block with a 5-hour reset needs 1 hour, otherwise 24 hours) and bounds a date-only natural reset by its day. The same expiry written two ways is one pasted reset; under an hour left is shown in minutes; a minimum balance with no balance recorded shows as unknown; fields named like JavaScript built-ins (for example "constructor") are kept on edit; a tab whose stored copy was removed elsewhere can no longer write its old data back. The last two reset expiries in the merge test that matched the owner's screenshot are synthetic now.
- Android check fixes (13 Dec 2026, owner request): each quota in the provider sheet has a Delete button (same confirm
  and two-tab guard as the detailed list; after a delete, focus returns to the provider tile); a reset rolled forward
  from a passed one is labelled "Estimated … · recorded reset passed" in the sheet. The provider ring is unchanged: a
  stale pool that inflates it can now be deleted from the sheet.
- Eighth independent review fixes (narrow, V1–V4 only, 13 Dec 2026): a reset known only by its date, with a known
  window length, is judged at every reset minute of that day and a state is shown only when all of them agree (so an
  earlier access end no longer turns an over-pace week into UNDER-USE); otherwise the 48h check applies as before.
  Import refuses a reset kind that is not a plain string and a projection interval that is not a positive finite number
  of hours (blank still allowed; stored data is not re-checked on load). Credit pools compare the share left from the
  amounts, with a 1e-12 tolerance, so the 40% line holds for counts up to 10^11. The oracle now also checks date-only
  reset days and amount ratios.
- Seventh independent reviews fixes (final bounded round, 13 Dec 2026): the projection rule now judges only uncapped windows, so a fresh week whose access or expiry ends 48–84 hours away is OK, not UNDER-USE (D7); every UNDER/OVER threshold tolerates floating-point error, so an exact 25-point gap is UNDER and an exact 100% projection is never UNDER; an imported non-finite window length gives no pace; an open provider sheet now ages the Full reset inventory (status, time left, unused count and the pressing-now check) on the same tick as Home, keeping focus; editor saves and the paste merge keep own fields with any name, including `__proto__` (D3); the OCR smoke reads the release history from the build instead of a fixed count; README describes the inventory field. 5-hour quotas stay outside pace and the D7 rule (R2: reading age only). A new test compares the pace states minute by minute with an integer decision table built from R2 and D7 (`tests/use_before_oracle.cjs`).
- Test privacy (AC7, owner answer 13 Dec 2026): the paste-parser fixtures that were transcribed from the owner's screenshots on 24 Nov 2026 (Claude, ChatGPT/Codex, Gemini, Antigravity, Grok, the Full resets list, the OCR evidence samples and the mobile decision test) now use synthetic percentages, reset times, dates and counts in the same layouts; the matching README example and browser-test paste changed too. Older commits still hold the earlier values.
- Known limits (owner decision 12 Dec 2026): two tabs saving within the same instant can still lose one save, because browser storage has no compare-and-write; the check right before each save covers every slower case. Rolling back to an earlier version and saving the Claude Duet editor there removes the reading times added here, so export a backup before rolling back.
- Data: optional `subs[].fullResets` and `subs[].creditPools` in the main JSON (owner decision 12 Dec 2026). Storage key, existing fields, Backup/Import of older files, F1 recovery and the 5-file Hosting allowlist are unchanged. No network call added. Synthetic tests only; Android and independent review NOT RUN.

## [Unreleased] · Option 1 PWA Polish

- Added one-tap Service Worker update banner (`New version ready · Tap to refresh`) and Backup `Check for app update` button with live status (`Up to date`, `Update ready — tap to refresh`, or `Offline`).
- Adopted Dr. Ajoy Majumder's calm aqua/teal palette (`#E3FDFD` canvas, `#FFFFFF` cards, `#A6E3E9` borders, `#CBF1F5` highlights, `#0B3B45`/`#085463` ink & accent) and cleaner spacing while keeping first two accounts and compact `Next weekly reset` cleanly above navigation on `320×568`.
- Eliminated duplicate window/pool labels (e.g. hiding `Weekly` directly under `Weekly`), surfaced direct quota `Update` actions first inside the Home account detail sheet, and added clean focus restoration.

## PR #34 ([PR #34](https://github.com/refat247/-ai-quota-control-pwa/pull/34))

- Paired 5-hour and Weekly `% Left` balances by account on the first mobile Home screen, keeping separate pools, truthful `Unknown`/`Not tracked`/`At limit` states, and preserved priority ordering.

## PR #31 ([PR #31](https://github.com/refat247/-ai-quota-control-pwa/pull/31))

- Backup shows the running build revision and an offline-readable release history.

## PR #33 ([PR #33](https://github.com/refat247/-ai-quota-control-pwa/pull/33))

- Home adds Check before starting. Quotas groups pools by account and records when and how a usage reading was saved. Unknown and old readings are labelled.

## PR #32 ([PR #32](https://github.com/refat247/-ai-quota-control-pwa/pull/32))

- Made the earliest weekly reset and Dhaka time easier to scan on mobile. Quotas makes Used, Left and warnings clearer.

## PR #30 ([PR #30](https://github.com/refat247/-ai-quota-control-pwa/pull/30))

- Dates shows read-only SI Resets announcements with source links, Dhaka timestamps and an offline cache that retains the last successful fetch time.

## PR #29 ([PR #29](https://github.com/refat247/-ai-quota-control-pwa/pull/29))

- Home ranks unused quota by its reset or verified access end. Planned cancellation is separate. Quick Update and scoped OCR pin the account and pool.

## PR #28 ([PR #28](https://github.com/refat247/-ai-quota-control-pwa/pull/28))

- Home surfaces unused weekly pools in reset order and shows their remaining balances.

## PR #27 ([PR #27](https://github.com/refat247/-ai-quota-control-pwa/pull/27))

- Improved mobile account labels and Quick Update, added OCR Back and visible save confirmation, and rejected invalid import dates before replacing data.

## PR #26 ([PR #26](https://github.com/refat247/-ai-quota-control-pwa/pull/26))

- Shipped on-device screenshot OCR to Firebase. Review account and quota, balance, reset and expiry suggestions before saving.

## PR #25 ([PR #25](https://github.com/refat247/-ai-quota-control-pwa/pull/25))

- Added Gemini, Antigravity and Grok layouts to the usage paste and OCR review work.

## PR #24 ([PR #24](https://github.com/refat247/-ai-quota-control-pwa/pull/24))

- Added review of full-reset entries and their expiry dates. No automatic redemption.

## PR #23 ([PR #23](https://github.com/refat247/-ai-quota-control-pwa/pull/23))

- Added reset-time suggestions to OCR review.

## PR #22 ([PR #22](https://github.com/refat247/-ai-quota-control-pwa/pull/22))

- Introduced Paste usage text and the local OCR preview.

## [3.3.1] · PR #19 ([PR #19](https://github.com/refat247/-ai-quota-control-pwa/pull/19))

- Improved compact quota lists, usage rings, the Backup flow, date shortcuts and mobile editing.

## [3.3.0] · PR #18 ([PR #18](https://github.com/refat247/-ai-quota-control-pwa/pull/18))

- Introduced provider and model tiles, compact Plans and date filters.

## [3.2.0] · PR #17 ([PR #17](https://github.com/refat247/-ai-quota-control-pwa/pull/17))

- Added individual model summaries, a usage colour legend and expandable upcoming dates.

## [3.1.0] · PR #16 ([PR #16](https://github.com/refat247/-ai-quota-control-pwa/pull/16))

- Added Home search, reset and window filters, pinned accounts and two display densities.

## [3.0.3] · PR #15 ([PR #15](https://github.com/refat247/-ai-quota-control-pwa/pull/15))

- Fixed renewal-date sorting so Home renders when multiple plans have renewals.

## [3.0.3] · PR #14 ([PR #14](https://github.com/refat247/-ai-quota-control-pwa/pull/14))

- Added a safe Backup route if Home cannot render.

## PR #13 ([PR #13](https://github.com/refat247/-ai-quota-control-pwa/pull/13))

- Integrated the compact Home view with the storage recovery changes.

## PR #12 ([PR #12](https://github.com/refat247/-ai-quota-control-pwa/pull/12))

- Grouped provider quotas on Home with separate 5-hour and weekly summaries.

## PR #11 ([PR #11](https://github.com/refat247/-ai-quota-control-pwa/pull/11))

- Added read-only recovery for malformed records and safer quota writes.

## PR #5 ([PR #5](https://github.com/refat247/-ai-quota-control-pwa/pull/5))

- Added checks for dependency updates.

## PR #4 ([PR #4](https://github.com/refat247/-ai-quota-control-pwa/pull/4))

- Added the protected Firebase Hosting release workflow.

## [3.0.2] · PR #3 ([PR #3](https://github.com/refat247/-ai-quota-control-pwa/pull/3))

- Guided first-time users through creating a Plan before adding a quota.

## [3.0.1] · PR #2 ([PR #2](https://github.com/refat247/-ai-quota-control-pwa/pull/2))

- Added pasted JSON, export-before-replace confirmation and stronger shared-origin import protection.

## [3.0.0] · PR #1 ([PR #1](https://github.com/refat247/-ai-quota-control-pwa/pull/1))

- First public PWA with browser-local quota records, JSON backup and an offline shell.

## 2.1.0 · Offline HTML

- Added a saved HTML download so edits could be carried into another browser session.

## 2.0.0 · Offline HTML

- Added a mobile-first, standalone dashboard with offline use.

## 1 · Original offline HTML

- The first standalone quota dashboard.
