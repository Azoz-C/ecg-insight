# Phase 6D-B external activation handoff

## Status

**`EXTERNAL_ACTIVATION_PACKAGE_READY`** — the two communications and ordered operational tracker are ready for user review. No external action has been taken.

- ISP author inquiry: `NOT_SENT`.
- Independent custodian: `NOT_ASSIGNED`.
- G1 acquisition: `BLOCKED`.
- G2 development-reference review: `BLOCKED`.
- G3 independent scoring: `BLOCKED`.
- Independent scoring: `NOT_AUTHORIZED`.
- Research-candidate promotion: `NOT_AUTHORIZED`.

## Prepared materials

- [`isp-author-email-ready.md`](isp-author-email-ready.md) — copy-ready email recommending Aram Avetisyan as the first recipient. The public address comes from the author footnote in the cited paper; no corresponding author is designated. This is not evidence of his rights-holder authority.
- [`institutional-custodian-request.md`](institutional-custodian-request.md) — generic institutional request for a separate custodian and protected environment; no institution or individual is invented.
- [`external-action-tracker.md`](external-action-tracker.md) — ordered steps, role matrix, required evidence, current statuses, and response-processing instructions. It reuses the existing author-response and scientific gate registers.

## Exact next user action

Review the author email and the institutional request. If you want to proceed, select/confirm the author recipient and an appropriate institutional contact, then authorize sending each communication. Neither draft has been sent. Until actual replies and independent verification exist, keep the author response items unresolved and keep G1, G2, and G3 blocked.

## What can happen after replies

After an authorized response or institutional appointment is provided, Codex can help record the response against `Q01`–`Q08`, compare claims to supporting evidence, update the existing evidence register without replacing prior snapshots, and prepare the next gate package. A proposed custodian remains unassigned until the institution confirms the appointment and authority. Custody remains unestablished until authorized parties provision the environment and complete the existing C01–C14 verification checklist.

## Repository baseline and preservation

The Phase 6D-B implementation commit is `6f1f8d13108b531d49aa3ee9baf71f808fc8dc91`. No later consolidation commit exists. The previous worktree contains an untracked `docs/priority6/phase6db/phase6db-consolidated-report.md`; this activation branch was based on the committed Phase 6D-B HEAD and left that uncommitted report untouched in its original worktree.

This package does not send email, acquire ISP data, access reserved LUDB records, alter accounts/ACLs/backups, perform accuracy scoring, or modify production algorithms.
