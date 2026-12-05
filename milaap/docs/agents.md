# How Milaap Uses AI Agents Safely

Milaap reunites families separated by floods in Pakistan. Because a wrong message or a false
match can traumatize a distressed family—or expose a vulnerable child—Milaap separates
**what the AI agent decides**, **what deterministic code enforces**, and **what humans decide**.

---

## 1. What the Agent Decides (Intake Agent)

The **Intake Agent** processes inbound SMS conversations (Roman Urdu, Urdu script, English, or
mixed) and decides:

- **Plan:** At the start of every run, the model records a 1–6 step plan (`record_plan`).
- **Information extraction:** Which fields are present in the SMS thread (name, age, sex,
  home village/district, last-seen place/time, clothing, distinguishing marks) with confidence
  and short evidence quotes (`update_report`).
- **Follow-up questions:** Whether a key detail is missing, which single topic to ask about next
  (`name`, `age`, `sex`, `origin`, `last_seen`, `appearance`), and how to phrase a polite,
  short Roman Urdu SMS (`ask_followup`).
- **Handoff or escalation:** Whether the report has enough information to search
  (`mark_ready_for_search`), needs to wait for a reply, or must be escalated to a coordinator
  (`escalate`).

### Verification Agent

Once the deterministic matcher finds a candidate (`candidate_found`), the **Verification
Agent** confirms whether the reporting family is truly this person's family—without ever
revealing anything about the found person or seeing the private-fact answer:

- **Plan & topic selection:** Records a plan (`record_plan`) and picks the most distinctive
  unused private-fact topic (`choose_fact`, e.g., a sibling's name over a village name).
- **Question phrasing:** Sends a short, kind, GSM-7 Roman Urdu question
  (`send_verification_question`).
- **Claim extraction & handoff:** Extracts the family's claimed answer from their reply
  (`extract_claim`), submits it to code for grading (`submit_for_grading`), and—based only
  on the returned grade (`match`, `partial`, `no_match`)—either proposes the match for
  approval (`propose_match`), asks one clarifying/follow-up question, rejects and advances
  (`reject_candidate`), or escalates (`escalate`).

---

## 2. What Code Decides (Hard Boundaries, Not Just Prompts)

Every boundary is enforced in Python (`app/agents/guards.py`, `app/agents/runtime.py`,
`app/agents/intake/tools.py`, `app/agents/verification/guards.py`,
`app/agents/verification/tools.py`, `app/services/verification.py`,
`app/services/actions.py`, and `app/services/matcher.py`):

- **Strict scope:** Tools never accept a `case_id`, `candidate_id`, `person_id`, `phone`, or
  `user_id` argument (`extra="forbid"`). Scope comes strictly from `AgentContext`, so
  prompt-injected SMS text cannot redirect messages or inspect other cases.
- **Private answers never reach the model:** The Verification Agent sees fact **topics** only.
  It extracts what the family *claims*; `grade_claim()` in `app/services/verification.py`
  normalizes, checks `keyed_hash`, or decrypts in-function to compare variants and fuzzy
  similarity, returning only `match`, `partial`, or `no_match`. The answer is never logged,
  returned by any API, or sent to any LLM.
- **Pre-send leak check:** `check_question_leak()` blocks any verification SMS containing the
  camp name/district, ref no, found person's name/village (unless already given by the
  family), phone-like digits, or deny-list words meaning "found", "camp", or "safe" in Roman
  Urdu, Urdu script, and English. Refusals are logged as `guard` steps and the model must
  rephrase.
- **Plan-first, budgets & limits:** Every run must call `record_plan` first, is capped at
  `AGENT_MAX_STEPS` (8) and `AGENT_RUN_TIMEOUT_SECONDS` (90 s), and runs under a PostgreSQL
  advisory lock per case. Intake is limited to 2 follow-ups; Verification is limited to 2
  questions per candidate, 1 active verification per case, and 24-hour expiry (`verify.expire`).
- **SMS safety & staff-edit protection:** Outbound SMS must be GSM-7 only and fit in 1
  segment (≤ 160 chars) for agent questions, and are blocked if the contact opted out
  (`STOP`/`BAND`). Staff-edited fields (`edited_by_staff`) are never overwritten.
- **Deterministic matching & action execution:** Matching is 100% deterministic
  (`app/services/matcher.py`). Reunification actions (`app/services/actions.py`) run **only**
  after stored human approvals satisfy all rules (idempotent, single transaction, 6-digit
  pickup code stored only as `keyed_hash`).
- **Resilient fallback:** If Gemini fails (429/5xx/timeout), `ResilientModel` retries with
  backoff, tries Ollama (`qwen2.5:3b`), and for intake hands off to a deterministic rule-based
  extractor (`app/agents/intake/fallback.py`).
- **Model budget & circuit breaker:** Cases are capped at `LLM_MAX_RUNS_PER_CASE_PER_HOUR` (6),
  and total daily tokens are bounded by `LLM_DAILY_TOKEN_BUDGET` (500,000). Repeated 429s (3+)
  or an exhausted daily budget open a 5-minute circuit breaker that routes directly to the
  fallback provider.

## 3. Inbound SMS Routing Matrix

| Open case status | Action on inbound SMS | Job enqueued | New case? |
| --- | --- | --- | --- |
| *(none)* / `reunited` / `closed` | Creates new case + acknowledgement SMS | `intake.process`, `case.acknowledge` | Yes |
| `received`, `needs_info` | Appends to thread | `intake.process` (debounced) | No |
| `verifying` | Appends to thread, links to pending verification | `verify.process_reply` (debounced) | No |
| `searching`, `no_match_watching`, `candidate_found`, `awaiting_approval`, `reunification_sent`, `escalated` | Appends to thread & updates timestamp | None | No |
| `STOP` / `BAND` (any status) | Marks contact opted out, sends confirmation | `sms.send` (`confirm`) | No |

---

## 4. What Humans Decide

- **Camp registration & private facts:** Volunteers and coordinators register found children at
  camps and record encrypted private facts (e.g., mother's name, younger sister's name).
- **Coordinator approval (human-in-the-loop):** The Verification Agent can only *propose* a
  match (`awaiting_approval`). A coordinator reviews the side-by-side **Match Card** and
  decides: **Approve reunion** (with meet time), **Ask another question**, or **Reject**.
  Children under 5 require **two different coordinators** to approve.
- **In-person handover at the camp desk:** Only after approval does the family receive the
  camp name, meet time, and a one-time 6-digit pickup code. Camp staff verify that code in
  person at the desk (locked and escalated after 5 wrong attempts; 24-hour no-show check).
- **Manual overrides & escalations:** Staff can edit any case field, send manual SMS, re-run
  intake or matching, cancel a scheduled reunification, and handle escalated cases.
