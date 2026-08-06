---
name: Wildlife Trail Explorer
description: A field-notebook-styled tool for seeing what wildlife has been observed along a specific walking or cycling route.
colors:
  field-sage: "#8eb19d"
  moss-deep: "#4f7a64"
  amber-flag: "#d97706"
  amber-flag-deep: "#b45309"
  paper: "#ffffff"
  ink: "#08060d"
  slate: "#6b6375"
  hairline: "#e5e4e7"
  parchment: "#f4f3ec"
typography:
  display:
    fontFamily: "system-ui, 'Segoe UI', Roboto, sans-serif"
    fontSize: "56px"
    fontWeight: 500
    lineHeight: 1.2
    letterSpacing: "-0.03em"
  body:
    fontFamily: "system-ui, 'Segoe UI', Roboto, sans-serif"
    fontSize: "18px"
    fontWeight: 400
    lineHeight: "145%"
    letterSpacing: "0.18px"
  label:
    fontFamily: "ui-monospace, Consolas, monospace"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: "135%"
rounded:
  sm: "4px"
  md: "6px"
  lg: "8px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
  xxl: "32px"
components:
  button-primary:
    backgroundColor: "{colors.moss-deep}"
    textColor: "{colors.paper}"
    rounded: "{rounded.md}"
    padding: "8px 14px"
  button-secondary:
    backgroundColor: "transparent"
    textColor: "{colors.slate}"
    rounded: "{rounded.md}"
    padding: "6px 12px"
  input:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "8px 10px"
  card:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.lg}"
    padding: "10px"
  chip:
    backgroundColor: "{colors.parchment}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "1px 6px"
---

# Design System: Wildlife Trail Explorer

## Overview

**Creative North Star: "The Field Notebook"**

This is a tool for recording and reading observations, not a marketing surface — it reads like a well-kept field notebook rather than a product dashboard. Every visual choice serves legibility and trust: plain hairline borders instead of shadows, one deliberate accent color instead of a palette, and honest instrumentation (load times, source attribution) instead of decoration. The system is flat and utilitarian by design — restraint is the aesthetic, not an absence of one.

Color is used the way a ranger would use a highlighter: rarely, and only to mark the one thing that matters right now. Moss-deep green marks the single primary action (the "Ask" button); field-sage marks smaller interactive touches (the timeline slider); amber is reserved exclusively for the seasonal "Keep an eye out" callout, so it always means the same thing wherever it appears. Everything else stays neutral: ink-black headings, slate-gray body text, parchment-tinted chips for metadata.

Explicitly rejected: gamified or playful treatments (no achievement-badge styling, no cartoon iconography, no celebratory motion), and glossy corporate-SaaS polish (no gradient hero treatments, no stock imagery, no dashboard sheen).

**Key Characteristics:**
- Flat surfaces, zero shadows — depth comes from 1px hairline borders and tonal background tints only.
- One accent color family (sage/moss green) used sparingly; amber is a completely separate, single-purpose semantic color for seasonal alerts.
- Generous, readable type at rest (18px/145% body) with a large, confident display size (56px) reserved for the page's single h1.
- Every async state has honest, specific feedback: animated loading dots, measured load times, explicit error text.

## Colors

A restrained palette: one accent family used sparingly, one semantic secondary reserved for a single meaning, and a quiet ink/slate/paper neutral scale that carries most of the interface.

### Primary
- **Field Sage** (`#8eb19d`): the accent's lighter register — used for small interactive marks (the timeline slider's `accent-color`) and, in dark mode, doubles as the solid button fill since it reads with enough contrast against dark text there. Sparse by design: this color should never cover more than a small control at a time.
- **Moss Deep** (`#4f7a64`): the accent's solid register — the fill for the single primary call-to-action (the "Ask" search button) against white text (light mode). Reserved for exactly one interactive element per view.

### Secondary
- **Amber Flag** (`#d97706`, used at low alpha as a tint background) / **Amber Flag Deep** (`#b45309`, used for text and the chevron icon): exclusively the color of the "Keep an eye out" seasonal-species callout. This is a one-to-one mapping — amber means "something seasonal to watch for" everywhere in the app, and nowhere else.

### Neutral
- **Paper** (`#ffffff`): base page background (light mode).
- **Ink** (`#08060d`): headings and high-emphasis text (species names, input text).
- **Slate** (`#6b6375`): body and secondary text — subtitles, metadata, scientific names, helper copy.
- **Hairline** (`#e5e4e7`): the single border color used throughout for panel dividers, card outlines, and input strokes.
- **Parchment** (`#f4f3ec`): the tint behind metadata chips and inline code.

### Dark Mode
Dark mode is a full token swap, not a filter: paper → `#16171d`, ink → `#f3f4f6`, slate → `#9ca3af`, hairline → `#2e303a`, parchment → `#1f2028`. Both Field Sage and Moss Deep collapse to the single lighter value (`#8eb19d`) in dark mode, since it reads with strong contrast (~7.6:1) against both the dark background and dark button text there.

### Named Rules
**The Rare Accent Rule.** The moss/sage accent appears on at most one or two small elements per view — the primary action button and the range-slider thumb. It is never used for large fills, backgrounds, or decoration.

**The One-Meaning Amber Rule.** Amber is reserved exclusively for the seasonal "previously seen" callout. It must never be reused for a different meaning (e.g. a generic warning or highlight) elsewhere in the app.

## Typography

**Display Font:** system-ui, 'Segoe UI', Roboto, sans-serif
**Body Font:** system-ui, 'Segoe UI', Roboto, sans-serif (same stack as display — the system does not currently distinguish faces, only size and weight)
**Label/Mono Font:** ui-monospace, Consolas, monospace

**Character:** A single, native system-font stack throughout keeps the interface feeling like plain, honest text rather than a branded typeface statement — consistent with the Field Notebook's plain-record voice.

### Hierarchy
- **Display** (weight 500, 56px → 36px → 28px across breakpoints, line-height 1.2, letter-spacing -0.03em): the single page h1, "Wildlife Trail Explorer."
- **Title** (weight 500, 24px → 20px, line-height 118%, letter-spacing -0.24px): section headings (h2), currently unused on the main screen but reserved for future sections.
- **Body** (weight 400, 18px → 16px below 1024px, line-height 145%, letter-spacing 0.18px): all running text, labels, and species metadata.
- **Label/Mono** (weight 400, 15px, line-height 135%): inline code and monospace badges.

### Named Rules
**The Proportional Tracking Rule.** Letter-spacing on display type is defined in `em`, not `px`, so it scales correctly across the responsive font-size steps instead of crushing at small sizes.

## Layout

The app is a single-viewport shell (`#root` is `height: 100svh; overflow: hidden`) — there is no page-level scroll; only the species panel scrolls internally. Above ~768px, the map and species panel sit side by side (map `flex: 3`, species panel `flex: 2`, capped between 320–420px wide); below 768px they stack vertically, with the map fixed to 42vh. A single hairline border (`var(--border)`) separates every major region: header from body, map from species panel, and each row within a panel from the next. Horizontal padding is consistently 16px (32px on the header at desktop); vertical rhythm inside panels runs 8–12px between rows, with 16–24px around section boundaries. Breakpoints: 1024px (type scales down), 768px (layout stacks), 480px (display type shrinks further).

## Elevation & Depth

Flat by design — zero shadows anywhere in the system (a `--shadow` custom property exists but is not applied to any element). Depth and grouping are conveyed entirely through 1px hairline borders and tonal background tints (the amber callout's tint, chip backgrounds, the error banner's red tint). This matches the "restrained and utilitarian" character of a field tool: nothing lifts off the page to demand attention.

### Named Rules
**The No-Lift Rule.** Nothing elevates. If an element needs to stand apart, give it a hairline border or a tonal background tint — never a shadow.

## Shapes

A tight three-step corner scale: 4px (chips, inline code — the smallest, most frequent elements), 6px (inputs, buttons, the species photo thumbnail), 8px (cards and the previously-seen callout container — the largest contained surfaces). Borders are uniformly 1px and solid; the only non-neutral border color is the amber callout's tinted border. No clipping, no asymmetric corners, no decorative geometry.

## Components

### Buttons
- **Shape:** 6px radius, no border on the primary button (fill provides definition); secondary buttons keep a 1px hairline border.
- **Primary:** solid Moss Deep fill (`#4f7a64` light / `#8eb19d` dark) with paper-colored text, weight 600, padding `8px 14px`. Disabled state drops to 50% opacity. Exactly one primary button exists per view (the "Ask" search button).
- **Secondary / Ghost:** transparent background, 1px hairline border, slate text; on hover the border and text both shift to ink (the "Start over" and "Clear" controls). No focus-ring styling is currently defined beyond the browser default — worth adding for keyboard users.

### Chips
- **Style:** parchment background, ink text, 4px radius, tight padding (`1px 6px`) — used for source-attribution badges (GBIF/iNaturalist/eBird) and inline stat labels.
- **State:** static/informational only; chips are not currently interactive or selectable.

### Cards / Containers
- **Corner Style:** 8px radius (species cards, the previously-seen callout); 6px for the smaller species-photo thumbnail.
- **Background:** paper by default; the previously-seen callout uses a low-alpha amber tint instead.
- **Shadow Strategy:** none — see Elevation & Depth.
- **Border:** 1px hairline on species cards; 1px amber-tinted border on the previously-seen callout.
- **Internal Padding:** 10px (species card), 10–12px (callout header/body).

### Inputs / Fields
- **Style:** paper background, 1px hairline border, 6px radius, ink text, `8px 10px` padding. Long placeholder text truncates with an ellipsis rather than overflowing (`text-overflow: ellipsis`, `min-width: 0`).
- **Focus:** no custom focus treatment defined — relies on the browser's default outline.
- **Disabled:** paired with the primary button's disabled state (50% opacity on the button; the input itself has no distinct disabled visual beyond the browser default).

### Disclosure / Chevron (signature component)
A button-reset row (no border, no background) with a small chevron that rotates 90° over 0.15s when expanded. Used identically for both the "Keep an eye out" callout and each species category group, so the interaction pattern is learned once and reused everywhere content can collapse.

## Do's and Don'ts

### Do:
- **Do** use Moss Deep as a solid fill only for the single primary action in a view; everything else stays neutral or amber (if it's genuinely the seasonal callout).
- **Do** define letter-spacing on display type in `em` so it scales with the responsive font-size steps.
- **Do** convey grouping and depth with a 1px hairline border or tonal tint, never a shadow.
- **Do** give every async state an honest, specific status message (a loading indicator, a measured time, or a plain-language error) rather than a silent gap.

### Don't:
- **Don't** introduce a second solid-fill accent color, a shadow, or a gradient — none exist in the system today.
- **Don't** reuse amber for anything other than the seasonal "previously seen" callout.
- **Don't** add playful/gamified treatments (achievement badges, cartoon icons, celebratory motion) or glossy corporate-SaaS polish (gradient heroes, stock imagery) — both were explicitly rejected as anti-references for this system.
