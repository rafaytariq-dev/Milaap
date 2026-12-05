# Milaap Design System & Crisis UX Guide

## Part A — Design Principles for a Crisis Tool

1. **Calm under pressure.** Coordinators are exhausted and working in noisy camps. Urgency is shown by **ordering and position**, not by red everywhere. Red is reserved for genuine danger (escalations, locked handovers, failed messages).
2. **Glanceable.** The most important number or action on each screen is readable in one second, from arm's length, on a cheap phone, in sunlight. High contrast (WCAG AA minimum, AAA for body text where possible), large touch targets (44 px minimum for primary controls and mobile navigation).
3. **Trust and accountability.** Every consequential item shows *who* or *what* did it and *when*: agent, deterministic rule, or staff member. Protected data (masked phone numbers, encrypted private-fact answers) carries a lock cue and a short explanation.
4. **Humane.** This software is about missing children. Copy is plain, respectful, and never playful. No celebratory confetti; reunions receive a quiet, warm confirmation.
5. **Bilingual-ready.** Urdu text renders in Nastaliq (`Noto Nastaliq Urdu`), right-to-left, with generous line height (`leading-[2.1]`); layouts never clip or break when a field contains Urdu.
6. **Low bandwidth.** Skeletons match the final layout to prevent layout shift, bundles stay small via per-route code splitting and tree-shaken icons, no non-essential images are loaded, and offline/reconnecting states degrade gracefully.
7. **The agent's work is legible.** A judge or coordinator can understand what the AI did and what it is not allowed to do without reading raw JSON. AI-generated items carry the dedicated `agent` violet tone, while human decisions carry the `human` teal tone.

---

## Part B — Design Tokens & Contrast Ratios

### Colour Palette (`src/styles/index.css`)

| Token | Hex | Role | Paired With | Contrast Ratio | WCAG |
| --- | --- | --- | --- | --- | --- |
| `--color-ink` | `#181C1B` | Primary body & headings | `#FFFFFF` (`surface`) | 16.9 : 1 | AAA |
| `--color-ink` | `#181C1B` | Primary body & headings | `#F7F4ED` (`paper`) | 15.3 : 1 | AAA |
| `--color-ink-muted` | `#525655` | Secondary metadata & labels | `#FFFFFF` (`surface`) | 7.67 : 1 | AAA |
| `--color-ink-muted` | `#525655` | Secondary metadata & labels | `#F7F4ED` (`paper`) | 6.93 : 1 | AA (Large AAA) |
| `--color-accent-700` | `#0A6359` | Links, active nav text, human badges | `#FFFFFF` (`surface`) | 7.14 : 1 | AAA |
| `--color-accent-700` | `#0A6359` | Active nav text, human badges | `#EEF7F5` (`accent-50`) | 6.55 : 1 | AA |
| `--color-accent-600` | `#0D7368` | Primary buttons | `#FFFFFF` text | 5.73 : 1 | AA |
| `--color-teal-900` | `#0B3F3B` | Desktop sidebar surface | `#F7F4ED` text | 10.6 : 1 | AAA |
| `--color-info` | `#1D4ED8` | Searching / verifying / running | `#EFF6FF` (`info-soft`) | 6.42 : 1 | AA |
| `--color-ok` | `#166534` | Verified / reunited / healthy | `#F0FDF4` (`ok-soft`) | 6.72 : 1 | AA |
| `--color-warn` | `#92400E` | Awaiting approval / guard block / fallback | `#FFFBEB` (`warn-soft`) | 6.34 : 1 | AA |
| `--color-danger` | `#991B1B` | Escalated / failed / locked | `#FEF2F2` (`danger-soft`) | 7.19 : 1 | AAA |
| `--color-danger-solid` | `#B91C1C` | Destructive confirm button | `#FFFFFF` text | 6.41 : 1 | AA |
| `--color-agent` | `#5B21B6` | **AI-only** badges, bubbles & timeline items | `#F5F3FF` (`agent-soft`) | 8.61 : 1 | AAA |
| `--color-human` | `#0A6359` | **Human-only** decisions & staff edits | `#EEF7F5` (`human-soft`) | 6.55 : 1 | AA |

### Typography (`@fontsource/inter` & `@fontsource/noto-nastaliq-urdu`)

- **Latin:** `Inter` (weights 400, 500, 600), self-hosted via `@fontsource/inter` to satisfy strict CSP without external font CDNs.
- **Urdu:** `Noto Nastaliq Urdu` (weights 400, 600), self-hosted via `@fontsource/noto-nastaliq-urdu`, applied via `.font-urdu` / `<UrduText>` with `dir="rtl"`, `lang="ur"`, and `leading-[2.1]` so Nastaliq ascenders/descenders never clip.
- **Scale:** 12 px, 14 px, 16 px, 18 px, 22 px, 28 px, 36 px.
- **Tabular numerals:** `tabular-nums` on all case numbers, reference numbers, scores, durations, timestamps, and KPI counts.

### Spacing, Radius, Elevation & Motion

- **Spacing:** 4 px base grid (`gap-1` = 4 px, `gap-2` = 8 px, `gap-3` = 12 px, `gap-4` = 16 px, `gap-6` = 24 px).
- **Radius:** `6px` (inputs, chips, inner items), `10px` (buttons, alerts, callouts), `16px` (cards, drawers, modals).
- **Elevation:** Two levels only — flat surface border (`border-line shadow-xs`) for cards/panels, and elevated overlay (`shadow-xl`) for dialogs, drawers, and search popovers.
- **Focus & Motion:** High-contrast 3 px `#0A6359` focus ring (`outline-offset: 2px`). Transitions capped at `150–200 ms` and automatically disabled under `@media (prefers-reduced-motion: reduce)`.

---

## Part C — Unified Status System (`src/components/ui/status.ts`)

Every status chip, desk lane header, filter option, and timeline badge maps through one source of truth (`STATUS_META`), returning `{ label, tone, icon, description }`:

- **Case statuses:** `received`, `needs_info`, `searching`, `no_match_watching`, `candidate_found`, `verifying`, `awaiting_approval`, `reunification_sent`, `reunited`, `escalated`, `closed`.
- **Match statuses:** `proposed`, `verifying`, `verified`, `rejected`, `approved`, `superseded`.
- **Verification results:** `pending`, `match`, `partial`, `no_match`, `expired`.
- **Reunification statuses:** `scheduled`, `completed`, `cancelled`, `no_show`.
- **Agent run & job statuses:** `running`, `succeeded`, `escalated`, `failed`, `fallback`, `queued`, `dead`.

Hovering or focusing a `<StatusChip>` exposes its one-line plain-English description via `<Tooltip>`.

---

## Part E — Microcopy & Voice Guide

- **Plain verbs:** Use direct action labels — `"Approve reunion"`, `"Ask another question"`, `"Complete handover"`, `"Register found person"`.
- **Explain consequences before actions:** Decision panels and confirmation dialogs state exactly what SMS or state transition will happen *before* the user confirms.
- **No internal jargon:** Refer to `"candidate"` as `"possible match"` in UI copy while keeping API keys intact.
- **Timestamps:** Show relative time (`"12 min ago"`) alongside exact Pakistan Standard Time (`"5 Dec, 3:40 pm PKT"`) on hover/secondary text.
- **Family-facing SMS:** Roman Urdu SMS previews and outbox bubbles remain verbatim as transmitted to families.
