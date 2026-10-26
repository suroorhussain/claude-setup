# Component Patterns Reference

## Component Anatomy Principles

Every component has three zones:
1. **Container** — defines the bounding box, sets fill, shadow, radius, border
2. **Content slots** — text, icons, images that vary
3. **Interactive layer** — hover fill, focus ring, active state

## Core Component Library

### Button

**Variants:** Primary, Secondary, Tertiary/Ghost, Destructive, Link
**Sizes:** Small (32pt height), Medium (40pt), Large (48pt)
**States:** Default, Hover, Focused, Active, Disabled, Loading

```
Button/Primary/Default
  container (Auto Layout, horizontal, hug)
    padding: 10pt 16pt (use tokens: button/primary/padding-v, /padding-h)
    fill: color/interactive/bg-default
    corner radius: radius/primitive/md (8pt)
    min-width: 80pt
  leading-icon (optional, 16×16, instance swap)
  label (text/label/md, color/text/on-brand)
  trailing-icon (optional, 16×16, instance swap)

States:
  Hover:    fill → color/interactive/bg-hover
  Focus:    fill → bg-default + 2pt ring: color/border/focus (offset 2pt)
  Disabled: fill → color/interactive/bg-disabled, label → color/text/disabled, opacity 0.5
  Loading:  label hidden, spinner centered

Component Properties:
  - Leading Icon: boolean (default: false)
  - Trailing Icon: boolean (default: false)
  - Label: text override
  - Size: variant (SM, MD, LG)
  - State: variant
```

### Input Field

**Variants:** Text, Email, Password, Number, Textarea, Select
**States:** Default, Focused, Filled, Error, Disabled

```
Input/Text/Default
  container (Auto Layout, vertical, hug width, fill width)
    gap: 4pt
  label (text/label/sm, color/text/secondary) — always above, never placeholder-only
  input-container (Auto Layout, horizontal, fill)
    padding: 10pt 12pt
    fill: color/surface/card
    border: 1pt color/border/default
    corner radius: radius/primitive/md
    min-height: 40pt
    leading-icon (optional)
    text-input (text/body/md, color/text/primary, fill parent)
    trailing-icon (optional)
  helper-text (text/label/sm, color/text/secondary) — optional
  error-text (text/label/sm, color/status/error-fg) — shown on error state

States:
  Focused: border → color/border/focus (2pt), fill → color/surface/card
  Error:   border → color/status/error-fg, error-text visible
  Disabled: fill → color/surface/subtle, text → color/text/disabled
```

### Card

**Variants:** Default, Interactive (clickable), Selected, Disabled
**Types:** Content card, Product card, Stats card, Profile card

```
Card/Default
  container (Auto Layout, vertical)
    padding: 16pt (token: card/padding)
    fill: color/surface/card
    border: 1pt color/border/subtle
    corner radius: radius/primitive/lg (12pt)
    drop shadow: 0 2 8 0 rgba(0,0,0,0.08) — MANDATORY, no naked cards
    gap: 12pt

Interactive card adds:
  hover: fill brightens slightly, shadow increases to 0 4 16 0 rgba(0,0,0,0.12)
  cursor: pointer annotation for dev handoff

Content zones (all optional, use component properties):
  - media-slot: image/video/illustration at top
  - header: title + subtitle
  - body: content area
  - footer: actions, metadata
```

### Badge / Tag

```
Badge/Status/Success
  container (Auto Layout, horizontal, hug)
    padding: 2pt 8pt
    fill: color/status/success-bg
    corner radius: radius/primitive/full (pill)
    gap: 4pt
  dot (6pt circle, fill: color/status/success-fg) — optional
  label (text/label/sm, color/status/success-fg)
```

### Modal / Dialog

```
Modal/Default
  overlay (full screen, fill: gray @50% opacity, blur: 8pt)
  container (Auto Layout, vertical)
    width: 480pt (desktop), full-width minus 32pt (mobile)
    padding: 24pt
    fill: color/surface/overlay
    corner radius: radius/primitive/xl (16pt)
    drop shadow: 0 8 32 0 rgba(0,0,0,0.16) — heavy shadow for high elevation
    gap: 16pt
  header (horizontal, space-between)
    title (text/heading/md)
    close-button (icon button)
  divider (1pt, color/border/subtle)
  body (text/body/md, color/text/secondary)
  footer (horizontal, gap 8pt, end-aligned)
    secondary-action (Button/Secondary)
    primary-action (Button/Primary)
```

### Navigation — Top Bar

```
Nav/Top/Desktop
  container (Auto Layout, horizontal, fill width)
    height: 64pt
    padding: 0 24pt
    fill: color/surface/card
    border-bottom: 1pt color/border/subtle
    drop shadow: 0 1 4 0 rgba(0,0,0,0.06)
    align-items: center
    space-between layout
  logo-zone (auto, hug)
  nav-items (horizontal, gap 4pt)
    Nav/Item/Default per link
  action-zone (horizontal, gap 8pt)

Nav/Item/Default
  container (Auto Layout, horizontal, hug)
    padding: 8pt 12pt
    corner radius: radius/primitive/md
    gap: 6pt
  icon (optional, 16pt)
  label (text/label/md, color/text/secondary)

  Active state:
    fill: color/surface/subtle
    label: color/text/primary, font-weight: semibold
```

### Toast / Notification

```
Toast/Success
  container (Auto Layout, horizontal)
    width: 360pt max
    padding: 12pt 16pt
    fill: color/surface/overlay
    border-left: 4pt color/status/success-fg
    corner radius: radius/primitive/md
    drop shadow: 0 4 16 0 rgba(0,0,0,0.12)
    gap: 12pt
    align-items: flex-start
  icon-zone
    icon (20pt, color/status/success-fg)
  content (Auto Layout, vertical, gap 2pt)
    title (text/label/md, color/text/primary) — optional
    message (text/body/sm, color/text/secondary)
  close-button (optional)
```

## Variant Strategy

### When to Use Variants vs. Component Properties

**Use Variants for:**
- States that change the visual appearance significantly (hover, error, focused)
- Size variations (SM, MD, LG) — different padding and font size
- Type variations with structural differences (outlined vs. filled button)

**Use Component Properties for:**
- Boolean show/hide (show leading icon: true/false)
- Text content (label, placeholder, helper text)
- Instance swap (icon slot → swap to different icon)
- Color scheme variations that only change token bindings

### Variant Naming:
```
Property: State      Values: Default, Hover, Focused, Active, Disabled, Error, Loading
Property: Size       Values: SM, MD, LG, XL
Property: Type       Values: Primary, Secondary, Ghost, Destructive
Property: Variant    Values: Filled, Outlined, Ghost
```

## Slot Pattern (Advanced)

For flexible container components (page sections, cards), use the **slot pattern**:

A slot is a designated content zone that accepts any child component.

```
Section/Hero
  container (full-width frame)
    padding: 80pt 0
  content-slot (Auto Layout, vertical, center-aligned)
    eyebrow-slot      (accepts: Badge, text, or null)
    headline-slot     (accepts: text node)
    body-slot         (accepts: text node)
    cta-slot          (accepts: Button group)
    media-slot        (right side or below, accepts: image/video)
```

## State Design Coverage

For every interactive component, you MUST design:

| State | When | Visual signal |
|---|---|---|
| Default | Rest state | Normal appearance |
| Hover | Mouse over (desktop) | Slightly elevated fill/shadow, cursor change |
| Focused | Keyboard focus | 2pt focus ring, color/border/focus |
| Active | Mouse down / tap | Slightly depressed, darker fill |
| Disabled | Not interactive | 50% opacity, `color/interactive/bg-disabled` |
| Loading | Async operation | Spinner, label hidden or replaced |
| Error | Validation failed | `color/status/error-*` tokens, error text |
| Empty | No content | Illustration + CTA, not blank space |
| Selected | Chosen item | Brand color indicator, checkmark |

## Elevation System

Use shadows to communicate the layer hierarchy:

| Level | Use case | Shadow |
|---|---|---|
| 0 — Flat | Background elements, inline items | None |
| 1 — Raised | Cards, inputs, pill buttons | `0 2 8 0 rgba(0,0,0,0.08)` |
| 2 — Floating | Dropdowns, tooltips, popovers | `0 4 16 0 rgba(0,0,0,0.12)` |
| 3 — Overlay | Modals, side drawers | `0 8 32 0 rgba(0,0,0,0.16)` |
| 4 — Critical | System alerts, toasts | `0 16 48 0 rgba(0,0,0,0.20)` |

Each higher level = larger spread, higher blur, slightly higher opacity.
