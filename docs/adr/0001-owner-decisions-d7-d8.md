# ADR-0001: Owner Decisions D7, D8 and Post-3.5.0 Lifecycle

- **Status:** Accepted
- **Date:** 2026-12-13 (recorded in repo 2026-12-14)
- **Owner:** Refat (project owner)
- **Related:** `docs/QUALITY_RUBRIC.md` (invariant I9), `docs/LIFECYCLE.md`, `tests/use_before_oracle.cjs`

## Context

Core product rules for the Use-before board and "Use first now" card were previously recorded only in Notion. Builders and independent reviewers needed those decisions directly inside the repository so they are never accidentally reversed or misread during audits.

## Decisions

### D7 — Pace decision table (uncapped windows only)

- Weekly and custom quota pools (and paced credit/Duet windows) are judged by the deterministic D7 pace table verified by `tests/use_before_oracle.cjs` (`npm test`, 1,487,918 pace cases).
- Verified plan access end or pool expiry caps the effective deadline and spend time; nothing is projected past access end or expiry.
- Do not change D7 thresholds or state transitions without an explicit new owner decision.

### D8 — 5-hour pools stay outside pace

- 5-hour (`5h`) quota pools are **not** judged by pace.
- Below 90% used (with a fresh, non-passed reading), a 5-hour pool's board badge stays `OK`.
- The 3.5.0 `"Resets soon · N% unused unless used now"` line (when ≥25% left and a timed reset is ≤60 minutes away) is an informational hint only; it must not change the badge from `OK`.

### Post-3.5.0 Lifecycle — Feature Freeze

- Once 3.5.0 is merged and live, this repository enters **Feature Freeze** (see `docs/LIFECYCLE.md`): no new features by default, only critical bug fixes, data-safety fixes, and security/dependency patches unless the owner explicitly re-opens active development.

## Consequences

- `AGENTS.md` and `docs/QUALITY_RUBRIC.md` treat D7 and D8 as non-negotiable invariants (I9).
- Any future change to D7, D8, or lifecycle mode requires a new ADR and explicit owner approval.
