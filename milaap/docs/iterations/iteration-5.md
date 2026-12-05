# Iteration 5 — Verification Agent, Coordinator Approval & Reunification

## Summary

Iteration 5 completes Milaap's core safety promise: **verify before you reveal, and a human approves every reunion.**

## Key Components

- **Database (`0007_verification`):** Added `verifications`, `approvals` (unique per `(match_candidate_id, decided_by)`), and `reunifications` (unique per `match_candidate_id`, storing only `pickup_code_hash`).
- **Verification Agent (`app/agents/verification/`):**
  - Runs on `verify.start` (triggered by matcher on `candidate_found` or coordinator `more_info`) and `verify.process_reply` (debounced inbound SMS when case is `verifying`).
  - Sees private-fact **topics** only; never receives answers, found-person identity, camp, ref no, village, or clothing.
  - Pre-send `check_question_leak()` blocks camp names/districts, ref nos, unmentioned found names/villages, phone numbers, and deny-list words ("found", "camp", "safe" in Roman Urdu, Urdu, English).
  - Deterministic `grade_claim()` (`app/services/verification.py`) compares normalized claims via `keyed_hash` and in-function decryption + `name_variants` + `SequenceMatcher`, returning only `match`, `partial`, or `no_match`.
  - Rejection cascades to the next qualifying candidate or moves the case to `no_match_watching` with a neutral Roman Urdu SMS.
  - Periodic `verify.expire` (every 10 minutes) expires unanswered verifications after 24 hours and escalates.
- **Coordinator Approval & Action Executor (`app/services/approvals.py`, `app/services/actions.py`):**
  - `GET /api/v1/approvals`, `GET /api/v1/matches/{id}`, `POST /api/v1/matches/{id}/decision`.
  - Under-5 found persons require two different coordinators to approve (`second_approval_required_by_other`).
  - `execute_reunification_approval()` runs deterministically in the same transaction, generates a 6-digit pickup code (`secrets`), stores only its `keyed_hash`, queues the reunification SMS, supersedes other candidates, and schedules `reunification.check` for `meet_at + 24h`.
- **Camp Desk Handover (`app/services/reunifications.py`):**
  - `GET /api/v1/reunifications`, `POST /api/v1/reunifications/{id}/complete`, `POST /api/v1/reunifications/{id}/cancel`.
  - Enforces camp scope for volunteers, counts failed attempts (locks and escalates after 5), marks `found_person` and `case` as `reunited`, and sends the confirmation SMS.
- **Frontend:**
  - `/approvals` queue with live nav count badge, `/matches/:id` side-by-side Match Card with SMS preview (`••••••`) and `ConfirmDialog`, Case page Verification timeline & Match Card links, Found Person page Handover banner, and 7-lane Desk.
