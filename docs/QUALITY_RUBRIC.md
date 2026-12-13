# Quality rubric and Definition of Done

Version: 1.0 · Status: DRAFT, waiting for owner approval to freeze · Written 13 Dec 2026

This file says what "done" means for any change to the app (`index.html`, `sw.js`, `manifest.webmanifest`).
Builders check their work against it before asking for review. Reviewers judge against it.
Changing it needs the owner's approval and a new version number here.

## 1. Product invariants

Each invariant must hold on every screen, at 320 px and 390 px wide, and as time passes with the page open.
"How to check" is the minimum evidence. A test that only checks a CSS class or a data attribute is not enough
where the user sees something (I7).

| ID | Invariant | How to check |
|---|---|---|
| I1 | **Truthful balance.** No screen shows a balance as current once its reset has passed, its reading is too old, or the plan's access has ended. It says "Last saved", "Access ended" or a stale state instead. | With each screen open (Home card, board, Home list, Quotas grid, provider sheet), advance the clock past a reset and past an access end, also while a control in that screen has focus. |
| I2 | **One truth.** The Use-first card, the Use-before board, the Home list, the Quotas grid and the provider sheet agree on a pool's state at the same moment. | Same fixture, same clock: compare the state shown in each place. |
| I3 | **Data safety.** The storage key `ai-quota-control-center-v1` and the stored format do not change. Reading and navigating never change the stored JSON. Older backups still import. Invalid input stops before anything is replaced. | Byte-compare stored JSON before and after read-only use; import an older backup; import a broken one. |
| I4 | **Offline and update.** The app opens offline after the first load. A service-worker update keeps the data. | Offline reload; old-version → new-version update with data present. |
| I5 | **Focus is never lost.** After any rebuild, tick, filter, toggle or dialog close, keyboard focus is on the same item, or on the nearest section heading if that item has gone. Never on the page body. When the focused item has not changed, no new focus event fires (a screen reader must not re-read it every minute). | Focus a control in each live section, advance the clock across a change, check `document.activeElement` and count `focusin` events. Same after closing a sheet opened from each section. |
| I6 | **Every row kind.** A feature that applies to board or sheet rows works for all four kinds: quota pool, credit pool, full reset, Duet window. Or it says, in the brief, which kinds are left out and why. | One fixture with all four kinds; run the feature on each. |
| I7 | **What is asserted is what is seen.** Highlights, colours, "last saved" greying and hidden or shown text are checked by computed style, visibility or a screenshot, not by class names alone. | Test assertions use `getComputedStyle`, `toBeVisible`, bounding boxes or an inspected screenshot. |
| I8 | **Robust text.** Long unbroken names, empty account names, two plans with the same name, long decimals, 0% and 100%, unknown usage, date-only resets and Bangla text: nothing overflows at 320/390, no raw HTML entities (`&lt;`) appear, and two different items never look identical. | The edge-case fixture (section 4) on every screen the change touches. |
| I9 | **Owner decisions hold.** D7 (pace decision table, uncapped windows only) and D8 (5-hour pools are outside pace; their badge stays OK below 90% used) are not changed without a new owner decision. | The D7 oracle in `npm test`; a 5-hour fixture for D8. |
| I10 | **Privacy.** Tests and screenshots use synthetic data only. No network request, analytics or provider sync is added. | Review the diff for `fetch`, `XMLHttpRequest`, new hosts; fixtures contain made-up names only. |

## 2. Definition of Done

### 2.1 Every change

- [ ] Brief written before work: goal, scope, frozen acceptance with one positive and one negative example.
- [ ] Version bumped everywhere `tests/verify.cjs` checks; `CHANGELOG.md` entry; README version line.
- [ ] `npm test`, `npm run build:hosting`, `python tests/browser_smoke.py` and
      `python tests/use_before_smoke.py <evidence dir outside the repo>` exit 0 locally, and the same run in CI.
- [ ] New behaviour has a test that fails on the base commit (negative check), and each new assertion is shown to
      catch its own fix when that fix is undone (mutation check).
- [ ] Self-audit against every invariant in section 1 that the change can touch, written down (which ones, how,
      result). Not only the findings already reported.
- [ ] Results labelled self-check. NOT_RUN is never reported as PASS.

### 2.2 By kind of change (in addition to 2.1)

| If the change… | Also required |
|---|---|
| shows or updates anything over time (countdowns, states, Use-first, board, grid, sheet) | I1, I2 and I5 checks with the clock advanced past a reset, an access end and an ordinary minute, with focus inside the section. |
| adds or changes something on board or sheet rows | I6: all four row kinds in one fixture. |
| shows a name, number or percentage | I8 edge-case fixture on each screen that shows it. |
| moves focus, opens or closes a dialog, rebuilds a section | I5 for each entry point (Home card, board, Home list, Quotas grid) and each exit (close button, Escape, back). |
| touches storage, import, export or the data format | I3 with an older backup and a broken file; owner decision before any format change. |
| touches `sw.js`, caching or the version | I4 update test with data present. |
| changes how something looks | Screenshots at 320 and 390 looked at by the builder; computed-style assertions (I7). |

## 3. Severity and what blocks a release

| Severity | Meaning |
|---|---|
| P0 | Data loss or corruption, privacy leak, app does not open. |
| P1 | An invariant broken on a common path, or a frozen acceptance criterion fails. |
| P2 | An invariant broken on an edge path (unusual data, rare timing, one entry point). |
| P3 | Cosmetic or wording; no invariant broken. |

- **Blocks merge:** any P0, any P1, any frozen acceptance criterion that fails, any I3 or I10 break.
- **P2 inside the changed area:** fixed in the same release unless the owner moves it to the backlog.
- **P2 outside the changed area, and P3:** written to the backlog with repro steps; they do not block.
- **Stop rule (Hub FPRA):** after two unsuccessful repairs of the same P0/P1 defect, stop and offer the owner
  rollback, redesign or HOLD.

## 4. Edge-case fixture (synthetic)

Every UI change is checked with at least these values, in addition to its own feature fixture:

- Plan names: one 190-character name with no spaces; two plans with the same name on different accounts; two with
  the same name and empty account names.
- Usage: `0`, `100`, `99.999`, `0.0000012345678901234567`, blank (unknown).
- Resets: one with a time a few minutes away, one date-only (no time), one already passed, none.
- Access: one plan whose verified access end is a few minutes away; one already ended; one cancelled plan.
- Row kinds: a quota pool, a credit pool, a full reset and a Duet window, all in one dataset.
- Bangla text in a plan or pool name.

## 5. Review protocol

- The reviewer gets: this file, the brief's frozen acceptance, the exact commit SHA, and the base SHA. Not the
  builder's results or verdicts.
- The reviewer reports PASS / FAIL / NOT_RUN for each frozen criterion and each invariant the change touches, then
  findings with severity from section 3.
- Findings outside this rubric are listed separately. They block only if P0 or P1.
- The reviewer does not edit, push, merge, deploy or write to any record (Notion, register, logs). The builder
  records the result.
