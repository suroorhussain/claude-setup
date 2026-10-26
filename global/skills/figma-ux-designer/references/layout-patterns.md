# Layout Patterns Reference

## Page Layout Templates

### Dashboard Layout

```
[Top Nav — 64pt height, full-width, sticky]
  ├── Logo (left)
  ├── Nav Links (center or left)
  └── User Actions (right: search, notifications, avatar)

[Sidebar — 240pt width, full-height, fixed]
  ├── App Logo / Workspace Switcher
  ├── Primary Navigation
  ├── Secondary Navigation  
  └── User Profile / Settings

[Main Content Area — fill remaining width]
  ├── [Page Header — 48-64pt]
  │     ├── Page Title (heading/xl)
  │     ├── Breadcrumb or description
  │     └── Primary Page Action (Button/Primary, right-aligned)
  │
  ├── [Metrics Row — optional]
  │     └── Stats Cards × 3-4 (equal width, 12-column grid)
  │
  ├── [Primary Content Area]
  │     └── Data Table / Card Grid / Chart
  │
  └── [Secondary Content — optional]
        └── Activity feed, filters, secondary data
```

### Landing Page Layout

```
[Nav Bar — transparent to solid on scroll]
  └── Logo | Links | CTA Button

[Hero Section — min 80vh]
  ├── Eyebrow label (Badge or small caps text)
  ├── Headline (display/2xl or display/xl, max 10 words)
  ├── Sub-headline (body/lg, max 2 lines, color/text/secondary)
  ├── CTA Group (Primary + Secondary button)
  └── Hero Visual (right side or below — screenshot, illustration, video)

[Social Proof Row]
  └── Logo strip or metrics ("10,000+ teams", "99.9% uptime")

[Feature Sections — alternating layout]
  ├── Left: Visual | Right: Text (or vice versa)
  ├── Grid of Feature Cards (3-col)
  └── Screenshot with annotation callouts

[Pricing Section]
  └── 3-column pricing cards

[CTA Section]
  └── Centered headline + button

[Footer]
  └── 4-col link grid + copyright
```

### Settings Page Layout

```
[Page Header]
  └── "Settings" title

[Two-column layout]
  ├── [Left: Settings Nav — 240pt]
  │     └── Category links (Profile, Security, Billing, etc.)
  │
  └── [Right: Settings Content — fill]
        ├── Section heading
        ├── Settings Form Groups
        └── Save button (sticky bottom or inline)

Settings Form Group pattern:
  container (vertical, gap 24pt)
    section-header (heading/sm + description)
    divider
    field-row (horizontal, space-between)
      field-label (vertical: label + helper text)
      field-input (right side, max 320pt width)
    divider
    field-row (repeat...)
```

### List + Detail Layout (Master-Detail)

```
[Two-panel layout]
  ├── [Left Panel — 320-400pt, scrollable]
  │     ├── Search / Filter bar
  │     └── List Items (each is a Card/List/Item component)
  │           ├── Avatar or icon
  │           ├── Primary label
  │           ├── Secondary meta
  │           └── Status badge
  │
  └── [Right Panel — fill, scrollable]
        ├── Detail Header
        ├── Detail Tabs (optional)
        └── Detail Content
```

### Auth Page Layout

```
[Two-column — Desktop]
  ├── [Left: Branding Panel — 50%]
  │     ├── Logo
  │     ├── Brand illustration or screenshot
  │     └── Social proof / testimonial
  │
  └── [Right: Form Panel — 50%]
        ├── Logo (mobile only)
        ├── Heading ("Sign in to [Product]")
        ├── OAuth buttons (Google, GitHub, etc.)
        ├── Divider ("or continue with email")
        ├── Form fields
        ├── Submit button (full-width)
        └── Footer link ("Don't have an account? Sign up")

Mobile: Single column, form only
```

## Grid Specifications

### Desktop (1440pt canvas)
```
Columns:     12
Margin:      80pt
Gutter:      24pt
Column width: (1440 - 160 - 264) / 12 = 84.67pt
```

### Tablet (768pt canvas)
```
Columns:     8
Margin:      40pt
Gutter:      16pt
```

### Mobile (390pt canvas)
```
Columns:     4
Margin:      16pt
Gutter:      16pt
```

## Responsive Breakpoints

| Breakpoint | Canvas | Behavior |
|---|---|---|
| Mobile | 390pt | 4-col, stacked layout, bottom nav |
| Mobile L | 480pt | 4-col, slightly wider |
| Tablet | 768pt | 8-col, side nav collapses to hamburger |
| Desktop | 1024pt | 12-col, full sidebar visible |
| Desktop L | 1440pt | 12-col, max-width container centered |
| Ultra | 1920pt | Same as 1440, content stays at 1440 max |

## Spacing Rhythm

Use spacing to create **visual grouping** (Gestalt proximity):

```
4pt  — Icon-to-label in same component
8pt  — Between items in a tight list
12pt — Between form label and input
16pt — Standard internal padding, between list items
24pt — Between form groups, between card rows
32pt — Between page sections (minor)
48pt — Between major page sections
64pt — Between macro page zones (hero / features / footer)
80pt — Full-width section vertical padding (top + bottom)
```

## Empty State Pattern

Never leave blank space. Every empty state needs:

```
Empty/State/Default
  container (centered, vertical, max-width 360pt)
    illustration (160pt SVG — friendly, not generic)
    title (heading/md, "No items yet")
    description (body/md, color/text/secondary, 2 lines max)
    cta (Button/Primary — optional, action to fill the state)
```

## Loading State Patterns

### Skeleton Loading (preferred for content-heavy views)
```
Replace text lines with: rounded rectangles, fill: color/surface/subtle
Add shimmer animation
Match the exact shape of the loaded content
Never use spinners for page-level loading
```

### Spinner Loading (for actions and small zones)
```
16pt spinner for inline/button
24pt spinner for card-level
48pt spinner for panel-level (only if skeleton isn't possible)
Color: color/interactive/bg-default
```

## Iconography Rules

- Use a **single icon library** throughout. Never mix styles.
- Size icons at: 16pt (inline/UI), 20pt (standard), 24pt (featured), 32pt+ (illustrations)
- Always pair icons with labels except for universally understood actions (close, search, back)
- Use `instance swap` component property on icon slots — never hardcode an icon path
- Icon color must inherit from text color variable, not be set independently

## Micro-Interactions (annotate for dev handoff)

Add interaction annotations to:
- Button hover states (150ms ease-out, fill transition)
- Modal entrance (200ms ease-out, fade + scale from 0.95)
- Toast entrance (300ms ease-out, slide from right)
- Dropdown open (150ms ease-out, expand + fade)
- Tab switch (200ms ease-in-out, underline slide)
- Page transitions (300ms fade or slide)

Use Figma's **Smart Animate** prototyping for key flows.
