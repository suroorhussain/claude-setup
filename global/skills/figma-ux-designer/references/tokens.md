# Design Token Reference

## Token Architecture — 3-Tier System

### Tier 1: Primitive Tokens
Raw values. Never used directly in components. Never exposed to consumers.

```
color/primitive/blue/50      #EFF6FF
color/primitive/blue/100     #DBEAFE
color/primitive/blue/200     #BFDBFE
color/primitive/blue/300     #93C5FD
color/primitive/blue/400     #60A5FA
color/primitive/blue/500     #3B82F6
color/primitive/blue/600     #2563EB
color/primitive/blue/700     #1D4ED8
color/primitive/blue/800     #1E40AF
color/primitive/blue/900     #1E3A8A

color/primitive/gray/0       #FFFFFF
color/primitive/gray/50      #F9FAFB
color/primitive/gray/100     #F3F4F6
color/primitive/gray/200     #E5E7EB
color/primitive/gray/300     #D1D5DB
color/primitive/gray/400     #9CA3AF
color/primitive/gray/500     #6B7280
color/primitive/gray/600     #4B5563
color/primitive/gray/700     #374151
color/primitive/gray/800     #1F2937
color/primitive/gray/900     #111827
color/primitive/gray/1000    #030712

spacing/primitive/1    4pt
spacing/primitive/2    8pt
spacing/primitive/3    12pt
spacing/primitive/4    16pt
spacing/primitive/5    20pt
spacing/primitive/6    24pt
spacing/primitive/8    32pt
spacing/primitive/10   40pt
spacing/primitive/12   48pt
spacing/primitive/16   64pt
spacing/primitive/20   80pt
spacing/primitive/24   96pt

radius/primitive/none  0pt
radius/primitive/sm    4pt
radius/primitive/md    8pt
radius/primitive/lg    12pt
radius/primitive/xl    16pt
radius/primitive/2xl   24pt
radius/primitive/full  9999pt
```

### Tier 2: Semantic Tokens
Purpose-named aliases. These are what components consume. Support modes (light/dark).

```
LIGHT MODE                                  DARK MODE
──────────────────────────────────────────────────────────────────

SURFACE / BACKGROUND
color/surface/default    gray/50            gray/950
color/surface/subtle     gray/100           gray/900
color/surface/card       white              gray/800
color/surface/overlay    white              gray/850
color/surface/inverse    gray/900           gray/50

BORDERS
color/border/subtle      gray/200 @20%      gray/700 @30%
color/border/default     gray/300           gray/600
color/border/strong      gray/400           gray/500
color/border/brand       blue/500           blue/400
color/border/focus       blue/500           blue/400

TEXT
color/text/primary       gray/900           gray/50
color/text/secondary     gray/600           gray/400
color/text/tertiary      gray/400           gray/600
color/text/disabled      gray/300           gray/700
color/text/inverse       white              gray/900
color/text/on-brand      white              white
color/text/brand         blue/600           blue/400
color/text/success       green/700          green/400
color/text/warning       amber/700          amber/400
color/text/error         red/700            red/400
color/text/info          blue/700           blue/400

INTERACTIVE
color/interactive/bg-default    blue/600    blue/500
color/interactive/bg-hover      blue/700    blue/400
color/interactive/bg-active     blue/800    blue/300
color/interactive/bg-disabled   gray/100    gray/800
color/interactive/border-focus  blue/500    blue/400

STATUS
color/status/success-bg   green/50          green/950
color/status/success-fg   green/700         green/300
color/status/warning-bg   amber/50          amber/950
color/status/warning-fg   amber/700         amber/300
color/status/error-bg     red/50            red/950
color/status/error-fg     red/700           red/300
color/status/info-bg      blue/50           blue/950
color/status/info-fg      blue/700          blue/300
```

### Tier 3: Component Tokens
Only for components with unique needs that can't be served by semantic tokens.

```
button/primary/bg-default       → color/interactive/bg-default
button/primary/bg-hover         → color/interactive/bg-hover
button/primary/padding-h        → spacing/primitive/4
button/primary/padding-v        → spacing/primitive/2-5  (10pt)
button/primary/radius           → radius/primitive/md

card/padding                    → spacing/primitive/4
card/radius                     → radius/primitive/lg
card/shadow                     0 2 8 0 rgba(0,0,0,0.08)
card/border-color               → color/border/subtle

input/padding-h                 → spacing/primitive/3
input/padding-v                 → spacing/primitive/2-5
input/radius                    → radius/primitive/md
input/border-default            → color/border/default
input/border-focus              → color/border/focus
input/border-error              → color/status/error-fg
```

## Figma Variable Collection Structure

```
📁 Primitives          (hidden from consumers, no modes needed)
  ├── color/primitive/*
  ├── spacing/primitive/*
  └── radius/primitive/*

📁 Semantic            (exposes light + dark modes)
  ├── color/surface/*
  ├── color/text/*
  ├── color/border/*
  ├── color/interactive/*
  └── color/status/*

📁 Spacing             (exposes density modes: comfortable / compact)
  ├── spacing/component/*
  └── spacing/layout/*

📁 Typography          (single collection, no modes)
  ├── font/size/*
  ├── font/weight/*
  └── font/line-height/*
```

## Naming Rules

1. Use `/` as the separator — Figma groups by `/` automatically.
2. kebab-case for multi-word segments: `bg-default`, `on-brand`.
3. Pattern: `category/group/property-modifier`
4. Never abbreviate beyond common industry shorthand (bg, fg, sm, md, lg).
5. Semantic tokens should describe **role**, not **appearance**: `text/secondary` not `text/gray`.

## Common Token Mistakes

| Wrong | Right | Why |
|---|---|---|
| `#3B82F6` in component fill | `color/interactive/bg-default` | Hardcoded breaks themes |
| `color/blue` | `color/interactive/bg-default` | Not semantic, breaks dark mode |
| `color/button-blue` | `color/interactive/bg-default` | Too specific, can't be reused |
| `16` in padding field | `spacing/primitive/4` | Hardcoded breaks density modes |
