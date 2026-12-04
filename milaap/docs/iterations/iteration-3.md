# Iteration 3 — SMS intake, cases and job worker

## Built

- SMS Gateway for Android local-server client using Basic auth, the documented `/message`
  payload, typed webhook events and HMAC-SHA256 timestamp validation.
- Encrypted reporter contacts, case records, message threads, transactional jobs, retry/backoff
  worker and in-process live event stream.
- Staff case APIs, walk-in intake, privacy-controlled phone reveal, manual SMS, close flow,
  opt-out handling and the labelled development test phone.
- Responsive Desk, Cases, New report, Case thread and Test phone pages.

## Endpoints

`GET/POST /cases`, `GET/PATCH /cases/{id}`, `GET /cases/summary`,
`POST /cases/{id}/close`, `/messages`, `/reveal-phone`, `POST /webhooks/sms`,
`GET /events`, and `POST /test-phone/inbound`, `GET /test-phone/outbox`.

## Database

Migration `0004_messaging` branches from `0002_kernel`, creating contacts, missing reports,
messages and jobs plus their domain enums and `case_no_seq`. Migration `0005_merge` joins the
`0003_registry` and `0004_messaging` branches into one deployable head.

## Setup and seed

Set `SMS_SENDER=test`, `SMS_TEST_PAGE_ENABLED=true`, and enable the worker for local demos.
Run `SEED_PASSWORD=<12+ chars> python -m scripts.seed_cases`; rerunning is idempotent.
For a real gateway, set its URL/Basic-auth credentials and webhook signing key, register the
HTTPS webhook URL ending in `/api/v1/webhooks/sms`, then set `SMS_SENDER=gateway`.

## Verification status

Static backend and frontend checks pass locally. Database, migration, Playwright and real-phone
checks require configured Neon URLs and Android hardware and were not claimed as run here.

## AI integration

No AI runs in this iteration. A later Intake Agent registers a handler for a new job type using
`@job_handler(...)`; inbound intake already persists and queues work transactionally.

## Known issues

- The event bus is process-local, so production should run a single API process or later move
  events to a shared broker.
- The pulled Iteration 2 frontend is incomplete; its missing pages do not block these routes.
