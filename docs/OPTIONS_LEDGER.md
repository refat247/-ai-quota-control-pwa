# Options & Decisions Ledger — AI Quota Track (PWA)

**Purpose:** Single living register inside this repo so the owner and any AI (Antigravity, Codex, Claude Code) can immediately see every option explored — **APPLIED**, **DEFERRED / UNEXPLORED**, and **REJECTED / TRAP_AVOID** — along with tradeoffs, evidence, and known edge cases.

> **Rule for all AIs:** Before proposing any architecture, hosting, OCR, data-format, or UI/UX option, scan this ledger and `docs/LIFECYCLE.md` + `docs/adr/0001-owner-decisions-d7-d8.md` first so we never re-propose rejected/trap options, violate Feature Freeze, or lose track of deferred options.

---

## 1. Applied Options (`✅ APPLIED`)

| ID | Option / Feature | Category | Tradeoff / Note | Evidence (Commit / Version) |
|---|---|---|---|---|
| **OPT-01** | Single-file local-first PWA (`index.html` + `sw.js` + `manifest.webmanifest`) on Firebase Hosting Spark (`$0`) | Architecture / Hosting | Zero server cost, private data stays in browser `localStorage` (`ai-quota-control-center-v1`), no cloud sync. | `v3.0.0`–`v3.7.0` |
| **OPT-02** | Owner D7 UNDER-USE pace rule & D8 5-hour exclusion from weekly pace warnings | Domain Logic | Locked in `docs/adr/0001-owner-decisions-d7-d8.md`; verified against `1,487,918` oracle cases. | `v3.4.0`–`v3.6.1` |
| **OPT-03** | Dual Hosting Package: manual 5-file `dist/` (`firebase.json`, zero network) vs CI `dist-ocr/` (`firebase.ocr-live.json`, pinned Tesseract.js 6.0.1 WASM + opt-in manual `si-resets.com` feed) | Hosting / OCR | Preserves offline privacy by default while giving on-device OCR + user-clicked announcements in production. | `v3.6.3` (`docs/LIFECYCLE.md`) |
| **OPT-04** | Headline-first visual hierarchy across all tabs + `Use first now` top Home card + same meaning-coded chip everywhere | Mobile UI | Owner-approved Feature Freeze exception (`v3.6.0`–`v3.6.1`); immediately answers "which quota to use first". | `v3.5.0`–`v3.6.1` |
| **OPT-05** | `M1`–`M8` & `K9.2 R1`–`R8` systemic hardening: fail-closed Web Locks (`navigator.locks`), strict import/usage validation, safe error boundaries, base + Hosting CSP (`frame-ancestors 'none'`), `>= 44px` touch targets, populated baseline→candidate SW upgrade test | Safety / Security | Eliminated cross-tab overwrites and silent bad-import coercions; one-time `v3.6.2→v3.6.3` open-tab rollout boundary documented in `docs/LIFECYCLE.md`. | `4421aaa` (`v3.6.3`, 2026-12-30) |
| **OPT-06** | **Pack A (1-Tap Date & Time):** Native `📅` calendar/clock picker (2-way synced, date-only preserved without inventing `09:00`), `Resets in [h] [m] Set time` helper, `-1h/+1h/-1d/+1d/Clear` nudge chips, Plan `+7d/+14d/+30d/Month end` presets | Mobile UX | Zero `localStorage` format change; eliminates manual `YYYY-MM-DD HH:MM` typing on mobile. | `a8dd855` (`v3.7.0`, 2026-12-30) |
| **OPT-07** | **Pack B (1-Screen Quick Update):** Side-by-side `Remaining %` / `Used %`, `-10%` / `+10%` nudge (guarded against blank/`badInput`), `100%–0% left` chips, `Just reset (0% + next)` (`5h`/`weekly` fallback, custom blank-cycle fail-closed), `Reset and verification` open by default, deduplicated title, `Paste text` jump (preserving preview focus) | Mobile UX | Entire Quick Update sheet fits on one mobile screen without scrolling. | `a8dd855` (`v3.7.0`, 2026-12-30) |
| **OPT-08** | **Pack C (Home, Header, Nav & Plans Polish):** Top-right pinned `% left` + multi-pool model sub-label + direct 1-tap `Update` button on Home `Use first now` rows, compact mobile topbar (`localClock` + `v3.7.0` pill), bottom-nav scroll-bleed veil, `<wbr>` underscore wrapping on Plans | Mobile UX | Confirmed visually on `412×915` & `320×568` (`0` overflow, `>= 44px` targets); PR #49 CI (`#52784760302`) PASS. | `a8dd855` (`v3.7.0`, 2026-12-30) |
| **OPT-09** | **`v3.7.1` Mobile Keyboard & Real-User Cross-Tab Polish:** (1) Stop Android keyboard popup on touch Quick Update open & chip clicks (verified `mInputShown=false` on `moto g85 5G`); (2) Surface expiring-soon `STALE` pools (`<=48h`) inside `Use first now` with 1-tap `Update` & visible account label; (3) Stronger Under-use amber badge (`7.42:1` AAA); (4) 1-tap `Still XX% · confirm now` in Quick Update (resets on subsequent `%` edits); (5) Direct 1-tap `Update` on `Check before starting`; (6) Compact duplicate `Next weekly reset`, 2-column `.home-custom-grid`, muted `.home-account-card.is-ended`, and truthful `#saveToast` / inline dialog status; (7) `Plans` live verified `Access ended`/`Access ends`/`Planned cancel` truth parity, 2-column mobile `Quotas` grid, opaque sticky `.form-actions` bottom mask, sheet `scrollTop=0` re-entry, section-scoped focus return, and `Backup` `<details>` chevrons | Mobile UX | Directly resolves friction observed across all 5 tabs on owner's real `moto g85 5G` (`1080×2400`) and Codex CLI R1 `P1-01..P1-04`/`P2-01..P2-07` without violating Rubric `D02`/`I1` or changing storage schema. | PR #50 (`v3.7.1`, 2026-12-30) |

---

## 2. Deferred / Unexplored Options (`⏸️ DEFERRED`)

| ID | Option / Idea | Category | Tradeoff & When to Revisit | Source / Date |
|---|---|---|---|---|
| **DEF-01** | **Usage Range Slider** inside Quick Update | Mobile UX | Adds vertical height (breaks 1-screen mobile fit) and hard to drag exact `%` (e.g., `96%`) on touch screens; `-10%/+10%` + `100%–0%` chips already cover fast updates. Revisit only if owner requests. | `2026-12-30` (`v3.7.0` triage) |
| **DEF-02** | **Direct 1-Tap Clipboard Auto-Paste (`navigator.clipboard.readText()`)** inside Quick Update | Mobile UX | Triggers repeated Chrome `"Allow paste"` permission prompts and risks parsing unrelated clipboard text. Current `Paste text` button jumps safely to Quotas preview. | `2026-12-30` (`v3.7.0` triage) |
| **DEF-03** | **Extra Cadence Preset Chips** (`Tomorrow 09:00`, `Next Mon 09:00`, `+4h/+3h`, `±30m`) | Mobile UX | Would clutter Quick Update beyond existing 8 date chips; `Resets in [h] [m]` + native `📅` picker already cover arbitrary times cleanly. | `2026-12-30` (`v3.7.0` triage) |
| **DEF-04** | **Dates Tab Mobile UX Review & Polish** | Mobile UX | Phone screenshot of `Dates` tab has not been inspected yet; keep in Feature Freeze unless real daily friction appears. | `2026-12-30` (`v3.7.0` triage) |
| **DEF-05** | **R3 Known Edge Case `D01` — Historical 2009 Dhaka DST `+1h` Nudge** | Edge Case | `parseBD` uses fixed `+06:00` while `Intl` `Asia/Dhaka` uses historical 2009 DST (+07:00), so nudging `2009-07-01 12:00` by `+1h` gives `14:00`. Zero impact on modern dates (`2025+`). Fix in next maintenance patch if touched. | Codex R3 Audit (`2026-12-30`) |
| **DEF-06** | **R3 Known Edge Case `D02` — 5-Way Literal `"Pool 1"/"Pool 2"/"Pool #2"` + `5-hour`/`5h` Model Alias Collision** | Edge Case / A11y | Only triggers if one plan has 5 identical-model/window pools with adversarial literal scopes (`"", "", "Pool 1", "Pool 2", "Pool #2"`) or literal model names `5-hour` vs `5h`. Fix in next maintenance patch if touched. | Codex R3 Audit (`2026-12-30`) |
| **DEF-07** | **Physical Android Chrome Manual Acceptance** (`v3.7.1` live refresh, offline SW reload, real multi-tab Web Locks, native picker UX, TalkBack) | Verification | Note: `v3.7.1` Quick Update soft-keyboard fix (`mInputShown=false`) and Save toast were verified on owner's physical `moto g85 5G` via USB `adb reverse`; live HTTPS SW upgrade, native picker & TalkBack remain post-deploy checks. | `2026-12-30` |
| **DEF-08** | **SW Upgrade Smoke `controllerchange` Wait (`P2-05`)** | Test Hygiene | In `tests/use_before_smoke.py` `run_sw_upgrade_smoke`, waiting explicitly for `controllerchange` before offline reload eliminates a rare local race; production SW behavior verified passing. Fix in next maintenance patch. | Codex R3 Audit (`2026-12-30`) |

---

## 3. Rejected / Trap-Avoid Options (`❌ REJECTED / TRAP_AVOID`)

| ID | Option | Reason Rejected / Boundary | Date |
|---|---|---|---|
| **REJ-01** | **Forced tab reload (`clients.navigate`) on Service Worker activation** | Risk of silently discarding unsaved editor drafts on already-open tabs; documented in `docs/LIFECYCLE.md`. | `2026-12-30` (`v3.6.3`) |
| **REJ-02** | **Cloud backend / provider API auto-sync / automatic subscription cancellation** | Explicitly out of scope (`docs/LIFECYCLE.md`, `README.md`); app is strictly manual, browser-local, `$0` static hosting. | `2026-12-14` |
| **REJ-03** | **Allowing private JSON import/edit on shared `refat247.github.io` origin** | Shared origin across GitHub Pages projects; permanently **HOLD / blocked** in favor of dedicated `ai-quota-e7258.web.app`. | `2026-12-14` |
| **REJ-04** | **Changing `localStorage` key (`ai-quota-control-center-v1`) or breaking legacy backup JSON schema** | Risk of orphaning owner's live phone quota records; all updates must remain 100% backward-compatible. | `2026-12-14` |
| **REJ-05** | **Silent 168h fallback on `Just reset` for unknown `custom` cycle pools, or inventing `09:00` on date-only picker values** | Violates Rubric `I1` / `R6` truthfulness; rejected during Codex R2 audit (`1117e44`). | `2026-12-30` |
