## Summary

- **Goal & scope:** <!-- One-line summary of the change and why it is allowed under docs/LIFECYCLE.md -->
- **Base SHA (`origin/main`):** `<!-- paste SHA -->`
- **Frozen acceptance (positive + negative example):**
  - Positive:
  - Negative:

## Definition of Done (`docs/QUALITY_RUBRIC.md`)

- [ ] Read `AGENTS.md`, `docs/QUALITY_RUBRIC.md`, and `docs/LIFECYCLE.md` before editing.
- [ ] Version bumped everywhere `tests/verify.cjs` checks (if releasing), plus `CHANGELOG.md` and `README.md`.
- [ ] Local commands all exit `0`:
  - [ ] `npm test`
  - [ ] `npm run build:hosting` (5 public-safe assets only in `dist/`)
  - [ ] `python tests/browser_smoke.py`
  - [ ] `python tests/use_before_smoke.py <evidence dir outside repo>`
- [ ] Negative check (new test fails on base commit) and mutation check (test catches undone fix) run and noted.
- [ ] Self-audit against applicable invariants `I1–I10` written below (labeled `self-check`; any `NOT_RUN` explicitly listed).
- [ ] Privacy & data safety: synthetic data only; `ai-quota-control-center-v1` key and format unchanged; no new network requests.
- [ ] Independent non-author review completed for release/behavioral changes.

## Self-check / Review Notes

- **Verified:**
- **NOT_RUN:**
