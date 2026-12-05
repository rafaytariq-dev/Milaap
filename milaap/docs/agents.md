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

---

## 2. What Code Decides (Hard Boundaries, Not Just Prompts)

Every boundary is enforced in Python (`app/agents/guards.py`, `app/agents/runtime.py`,
`app/agents/intake/tools.py`, and `app/services/matcher.py`):

- **Strict case scope:** Tools never accept a `case_id`, `phone`, or `user_id` argument
  (`extra="forbid"`). Scope comes strictly from `AgentContext`, so prompt-injected SMS text
  cannot redirect messages or inspect other cases.
- **Plan-first & step/time budgets:** Every run must call `record_plan` first, is capped at
  `AGENT_MAX_STEPS` (8) and `AGENT_RUN_TIMEOUT_SECONDS` (90 s), and runs under a PostgreSQL
  advisory lock per case so concurrent jobs never collide.
- **SMS safety & follow-up limits:** Follow-up SMS must be GSM-7 only and fit in 1 segment
  (≤ 160 chars), cannot repeat a previously asked `question_key`, cannot exceed
  `INTAKE_MAX_FOLLOWUPS` (2), and are blocked if the contact opted out (`STOP`/`BAND`).
- **Staff-edit protection:** Any field edited manually by a coordinator or volunteer
  (`edited_by_staff`) is never overwritten by the agent.
- **Privacy redaction:** Step logs redact phone numbers and secrets and are capped at 8 KB.
- **Deterministic matching:** Matching is 100% deterministic (`app/services/matcher.py`) using
  weighted factors (Name 0.35, Age 0.20, Sex 0.10 with hard exclusion on mismatch, Origin 0.20,
  Appearance 0.15). No LLM guesses who matches whom.
- **Resilient fallback:** If Gemini fails (429/5xx/timeout), `ResilientModel` retries with
  backoff, tries Ollama (`qwen2.5:3b`), and then hands off to a deterministic rule-based
  extractor (`app/agents/intake/fallback.py`)—recording `fallback` steps transparently.

---

## 3. What Humans Decide

- **Camp registration & private facts:** Volunteers and coordinators register found children at
  camps and record encrypted private facts (e.g., mother's name, family nickname).
- **Manual overrides & escalations:** Staff can edit any case field, send manual SMS, re-run
  intake or matching, close cases, and handle cases the agent escalated (`Needs a person` lane).
- **Never auto-notified:** Candidates are clearly labelled as suggestions. Nothing is shared
  with a family until verification and human approval (Iteration 5).
