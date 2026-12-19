---
name: "Resume Review — Design System"
description: "Calm, evidence-first B2B analytics design system for internal hiring review at a metals distributor."
---

## Overview

Resume Review — Excel & Cost Accountant is an internal hiring-review decision-support system for a metals distributor. Its personality is trustworthy, transparent, evidence-first, calm, and professional. The interface prioritizes dense, highly legible tables, verifiable verbatim citations, and non-alarming status indicators over decorative flair.

All hiring decisions are made by people; the tool only supports the review. To prevent bias, candidate photos, avatars, and gendered icons are strictly prohibited—names appear as plain text only. Statuses never rely on color alone: every badge pairs a semantic tint, an icon, and an explicit text label.

## Colors

The palette is strictly light-mode, pairing a deep navy structural sidebar with crisp white surfaces, cool slate borders, and semantic status tints reserved exclusively for meaning.

- **Primary (`#1E3A8A`):** Deep navy for the left navigation sidebar, primary headings, and structural anchors.
- **Action (`#2563EB`):** Action blue for primary buttons, links, active tabs, and keyboard focus rings.
- **Neutrals (`#F8FAFC`, `#FFFFFF`, `#E2E8F0`):** Cool slate page background, pure white cards/tables, and subtle 1px borders.
- **Semantic Statuses:**
  - **Yes / Met / Documented:** Green text (`#15803D`) on soft green (`#DCFCE7`) with a check icon.
  - **Maybe / Unverified / Uncertain / Needs review:** Amber text (`#B45309`) on soft amber (`#FEF3C7`) with an alert or partial icon.
  - **No / Not found / Not scored:** Slate text (`#475569`) on cool gray (`#F1F5F9`) with a minus or file icon. Never red—"No" means no evidence, not rejected.
  - **Documented mismatch (gates only):** Rose text (`#BE123C`) on soft rose (`#FFE4E6`) with an x-circle icon.
  - **Unusual text / Safety flag:** Purple text (`#6D28D9`) on soft violet (`#EDE9FE`) with a shield icon, kept distinct from all rating colors.

```yaml
colors:
  primary: "#1E3A8A"
  on-primary: "#FFFFFF"
  primary-muted: "#DBEAFE"
  sidebar-hover: "#1E40AF"
  sidebar-text: "#E2E8F0"
  action: "#2563EB"
  on-action: "#FFFFFF"
  action-hover: "#1D4ED8"
  background: "#F8FAFC"
  on-background: "#0F172A"
  surface: "#FFFFFF"
  on-surface: "#0F172A"
  surface-subtle: "#F8FAFC"
  surface-muted: "#F1F5F9"
  on-surface-muted: "#475569"
  border: "#E2E8F0"
  quote-border: "#CBD5E1"
  text-secondary: "#475569"
  text-muted: "#64748B"
  text-subtle: "#94A3B8"
  success-container: "#DCFCE7"
  on-success-container: "#15803D"
  warning-container: "#FEF3C7"
  on-warning-container: "#B45309"
  neutral-container: "#F1F5F9"
  on-neutral-container: "#475569"
  mismatch-container: "#FFE4E6"
  on-mismatch-container: "#BE123C"
  safety-container: "#EDE9FE"
  on-safety-container: "#6D28D9"
```

## Typography

All UI copy uses **Inter** for clean, neutral legibility across dense tables and evidence cards. Scores, ranks, months, and page counts use tabular numerals (`tabular-nums`) so columns align vertically.

```yaml
typography:
  headline-lg:
    fontFamily: "Inter"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 32px
    letterSpacing: -0.02em
  headline-md:
    fontFamily: "Inter"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: -0.01em
  headline-sm:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: -0.01em
  score-lg:
    fontFamily: "Inter"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.02em
  body-lg:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0em
  body-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0em
  body-sm:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0em
  label-lg:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
    letterSpacing: 0em
  label-md:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.01em
  label-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.02em
```

## Layout & Spacing

Desktop-first at 1440px wide, responsive down to tablet (1024px). A fixed 240px deep-navy left sidebar anchors navigation (`Upload`, `Ranking`, `Chat`, `Could not be assessed`, `Scoring rules`), paired with a 56px top bar and a persistent screening-support footer note on every screen. Content follows a strict 8px spacing grid with generous whitespace around dense data tables.

```yaml
spacing:
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 32px
  2xl: 48px
```

## Elevation & Depth

Flat, border-first hierarchy. Cards and tables sit on `#FFFFFF` over `#F8FAFC` with crisp 1px `#E2E8F0` borders rather than heavy drop shadows. Sticky table headers use a solid `#F8FAFC` background and 1px bottom border so scrolling rows remain legible.

## Shapes

Restrained, utilitarian corner radii: 8px on cards, panels, and quote blocks; 6px on buttons, inputs, and status badges.

```yaml
rounded:
  sm: 4px
  md: 6px
  DEFAULT: 8px
  lg: 12px
  full: 9999px
```

## Motion & Micro-interaction

Motion is minimal and functional. Interactive hover states and collapsible evidence disclosures transition smoothly without decorative bounce or looping animations.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  disclosure:
    duration: 180ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

- **Tone:** Calm, factual, objective, and non-judgmental. Unverified items prompt human review rather than implying rejection.
- **Verbatim fidelity:** Candidate names, job titles, dates, degrees, and file names are displayed exactly as written in the resume, clearly separated from calculated values (e.g., `Resume says: Mar 2021 – Present` vs. `Calculated: 69 months`).
- **Evidence-first:** Every score, rating, and chat claim links directly to its source file, section name, page number, and verbatim quote.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Table** → `@components/table.html` — `table-standard`, `table-interactive`, `table-selectable`
