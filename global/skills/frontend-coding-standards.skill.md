# Frontend Coding Standards Skill

## Overview
This skill ensures Claude Code adheres to the project's coding standards when writing React/TypeScript frontend code. These standards prioritize clean, maintainable, testable components with minimal cognitive load.

**This skill is completely self-contained** — all necessary guidance is included directly. No external references are needed during coding.

## Core Philosophy

**"Write your code as if the next person to maintain it is a psychopath who knows your address"**

The goal is to write well-tested, easy-to-understand code with minimal cognitive load that is easily extensible and maintainable. Write simple components that together achieve complex UIs.

## Golden Rules

### 1. Architecture First
Before writing any code, understand:
- What is the component's single responsibility?
- Where does it fit in the component tree?
- What state does it own vs. receive as props?
- What events does it emit to parents?
- How will it be tested?

### 2. Clean Code From the Get Go
Never merge poorly written code. Write the best code possible in the first pull request: **"Later equals never"** — LeBlanc's Law. This applies to the code your change writes or touches. Don't change code the task doesn't need; raise an improvement you notice elsewhere as a follow-up instead of adding it to the diff.

### 3. Be Consistent
Match the existing code style in the file you're editing. If the codebase uses function declarations, use function declarations. If it uses CSS custom properties, use CSS custom properties.

## Automation Standards

### New Project Setup

When starting or onboarding a React/TypeScript project, run this setup:

```bash
pnpm add -D \
  eslint @eslint/js \
  @typescript-eslint/parser \
  @typescript-eslint/eslint-plugin \
  eslint-plugin-react-hooks \
  eslint-plugin-react-refresh \
  eslint-config-prettier \
  globals \
  prettier
```

Then create these config files:

**`eslint.config.mjs`** (ESLint 9 flat config — expanded rules matching ruff enforcement depth):
```js
import js from '@eslint/js'
import globals from 'globals'
import tsPlugin from '@typescript-eslint/eslint-plugin'
import tsParser from '@typescript-eslint/parser'
import reactHooks from 'eslint-plugin-react-hooks'
import reactRefresh from 'eslint-plugin-react-refresh'
import prettierConfig from 'eslint-config-prettier'

export default [
  { ignores: ['.next/', 'out/', 'build/', 'node_modules/', 'next-env.d.ts'] },
  {
    files: ['src/**/*.{ts,tsx}'],
    languageOptions: {
      parser: tsParser,
      globals: { ...globals.browser, ...globals.es2020 },
      parserOptions: {
        ecmaVersion: 'latest',
        sourceType: 'module',
        ecmaFeatures: { jsx: true },
      },
    },
    plugins: {
      '@typescript-eslint': tsPlugin,
      'react-hooks': reactHooks,
      'react-refresh': reactRefresh,
    },
    rules: {
      ...js.configs.recommended.rules,
      ...tsPlugin.configs.recommended.rules,
      ...reactHooks.configs.recommended.rules,

      // React
      'react-refresh/only-export-components': ['warn', { allowConstantExport: true }],

      // TypeScript strict
      '@typescript-eslint/no-explicit-any': 'error',        // never use `any`
      '@typescript-eslint/no-unused-vars': ['error', { argsIgnorePattern: '^_', varsIgnorePattern: '^_' }],
      '@typescript-eslint/explicit-function-return-type': ['error', {
        allowExpressions: true,
        allowTypedFunctionExpressions: true,
        allowHigherOrderFunctions: true,
      }],
      '@typescript-eslint/consistent-type-definitions': ['error', 'interface'],  // interface for objects
      '@typescript-eslint/no-non-null-assertion': 'error',   // no ! assertions

      // Complexity & size (matching ruff PLR/C901 thresholds)
      'complexity': ['error', 6],              // C901: max cyclomatic complexity
      'max-params': ['error', 5],              // PLR: max function parameters
      'max-statements': ['error', 20],         // PLR: max statements per function
      'max-depth': ['error', 4],               // PLR: max nesting depth

      // Code quality
      'no-console': 'error',                   // T20: no console statements
      'no-debugger': 'error',
      'no-warning-comments': ['warn', { terms: ['todo', 'fixme', 'hack'], location: 'start' }],
      'no-var': 'error',
      'prefer-const': 'error',
      'eqeqeq': ['error', 'always'],           // strict equality only
      'no-nested-ternary': 'error',            // readability
      'no-else-return': 'error',               // RET: unnecessary else after return
      'no-undef': 'off',                        // TypeScript handles undefined checking
    },
  },
  prettierConfig,
]
```

**`.prettierrc`**:
```json
{
  "printWidth": 100,
  "singleQuote": true,
  "semi": false,
  "trailingComma": "all",
  "tabWidth": 2,
  "bracketSpacing": true,
  "jsxSingleQuote": false,
  "arrowParens": "avoid"
}
```

**`package.json` scripts** (add to existing scripts):
```json
{
  "lint": "eslint src/",
  "lint:fix": "eslint src/ --fix",
  "format": "prettier --write \"src/**/*.{ts,tsx,css}\"",
  "format:check": "prettier --check \"src/**/*.{ts,tsx,css}\"",
  "typecheck": "tsc --noEmit",
  "check": "pnpm run typecheck && pnpm run lint && pnpm run format:check",
  "test": "vitest",
  "test:run": "vitest run"
}
```

### Running Checks

| Command | Purpose |
|---------|---------|
| `pnpm run check` | Run all checks (types + lint + format) |
| `pnpm run lint` | Lint only |
| `pnpm run lint:fix` | Auto-fix lint issues |
| `pnpm run format` | Auto-format all files |
| `pnpm run typecheck` | Type check only |
| `pnpm run test` | Run tests (watch mode) |
| `pnpm run test:run` | Run tests once |

### Code Formatting (Prettier)
- Use `prettier` for consistent formatting
- **Print width: 100 characters**
- Single quotes, no semicolons (match project convention)
- Trailing commas: `all`

### Linting (ESLint — expanded rules matching ruff enforcement depth)
- Use `eslint` with `@typescript-eslint`, `eslint-plugin-react-hooks`, `eslint-config-prettier`
- `react-hooks/rules-of-hooks` (error) and `react-hooks/exhaustive-deps` (warn) enabled via recommended config
- `no-console` set to error — all console statements must be removed before merge
- `@typescript-eslint/no-explicit-any` set to error — use `unknown` and narrow
- `@typescript-eslint/explicit-function-return-type` set to error — all functions must declare return types
- `@typescript-eslint/consistent-type-definitions` enforces `interface` for object shapes
- `complexity` max 6, `max-params` 5, `max-statements` 20, `max-depth` 4 — matching Python ruff thresholds
- `eqeqeq` strict equality, `no-nested-ternary`, `no-else-return` — code quality
- `no-warning-comments` warns on TODO/FIXME/HACK — fix them, don't leave them
- `no-undef` disabled — TypeScript handles undefined variable checking

### Type Checking (TypeScript)
- Enable `strict: true` in `tsconfig.json`
- Enable `noUnusedLocals` and `noUnusedParameters`

### Git Hooks (Pre-commit)
Implement pre-commit hooks that run:
- `prettier` — format all source files
- `eslint` — lint all TypeScript/TSX files
- `tsc --noEmit` — verify types

## Project Structure

### File Organization

```
src/
  components/       # UI components (one per file)
    ComponentName.tsx
  hooks/            # Custom hooks (useXxx.ts)
  utils/            # Pure utility functions
  types.ts          # Shared type definitions
  constants.ts      # Shared constants
  App.tsx           # Root component
  main.tsx          # Entry point
  index.css         # Global styles (or split per component)
```

### Naming Conventions

| Type | Convention | Example |
|------|------------|---------|
| **Components** | `PascalCase` | `ItemList.tsx` |
| **Hooks** | `camelCase` with `use` prefix | `useDebouncedValue.ts` |
| **Utilities** | `camelCase` | `itemStorage.ts` |
| **Types/Interfaces** | `PascalCase` | `ListItem`, `ViewConfig` |
| **Constants** | `UPPER_SNAKE_CASE` | `MAX_ITEMS`, `STATUS_COLORS` |
| **Props interfaces** | `ComponentNameProps` | `ItemListProps` |
| **Event handlers** | `handle` prefix (internal), `on` prefix (props) | `handleClick`, `onClick` |
| **Booleans** | `is`/`has`/`should` prefix | `isLoading`, `hasError` |
| **CSS variables** | `--kebab-case` | `--text-primary` |

## Components

### Function Components Only
- Always use function declarations (not arrow expressions)
- Never use class components

```tsx
// GOOD
function UserCard({ name, email }: UserCardProps) {
  return <div>{name}</div>
}

// BAD
const UserCard = ({ name, email }: UserCardProps) => {
  return <div>{name}</div>
}

// BAD
class UserCard extends React.Component { ... }
```

### Component Size
- **Readability sets a component's size, not a line count.**
- Extract a sub-component or a hook when a component mixes unrelated concerns (data fetching, state logic and layout in one body), so a reader works through unrelated code to follow one change
- Each component file should contain **one exported component**
- Helper components in the same file are acceptable if small and only used there

### Props Interface
- Always define a named `Props` interface above the component
- Use `interface` (not `type`) for props — they're always objects
- Keep props flat — avoid passing entire objects when only a few fields are needed

```tsx
// GOOD — flat, specific props
interface StatusBadgeProps {
  name: string
  status: 'pending' | 'active' | 'error'
  onClick: () => void
}

// BAD — passing entire object
interface StatusBadgeProps {
  item: ListItem
  onClick: () => void
}
```

### Default Export
- One default export per component file
- The export name must match the filename

```tsx
// ItemList.tsx
function ItemList({ ... }: ItemListProps) { ... }
export default ItemList
```

## Hooks

### Custom Hooks
- Extract repeated stateful logic into custom hooks
- Name with `use` prefix
- Return typed values, not `any`
- Place in `src/hooks/` directory

```tsx
// GOOD — reusable hook
function useEscapeKey(onEscape: () => void): void {
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onEscape()
    }
    document.addEventListener('keydown', handler)
    return () => document.removeEventListener('keydown', handler)
  }, [onEscape])
}

// BAD — duplicated in every modal component
useEffect(() => {
  const handleEscape = (e: KeyboardEvent) => {
    if (e.key === 'Escape') onClose()
  }
  document.addEventListener('keydown', handleEscape)
  return () => document.removeEventListener('keydown', handleEscape)
}, [onClose])
```

### Hook Rules
- Never call hooks conditionally
- Always include all dependencies in `useEffect` / `useMemo` / `useCallback` deps
- Prefer `useMemo` for expensive computations, not for every variable
- Use `useCallback` for functions passed as props to memoized children

## State Management

### Local State
- Use `useState` for component-local state
- Keep state as close to where it's used as possible
- Lift state only when multiple siblings need it

### Derived State
- **Never store derived state** — compute it inline or with `useMemo`

```tsx
// GOOD — derived value
const filteredItems = items.filter(item => item.active)

// BAD — synced state
const [filteredItems, setFilteredItems] = useState<Item[]>([])
useEffect(() => {
  setFilteredItems(items.filter(item => item.active))
}, [items])
```

### State Shape
- Keep state minimal — store the least amount possible
- Use union types for mutually exclusive states

```tsx
// GOOD — discriminated union
type RequestState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; data: Data }
  | { status: 'error'; error: string }

// BAD — multiple booleans
const [isLoading, setIsLoading] = useState(false)
const [error, setError] = useState<string | null>(null)
const [data, setData] = useState<Data | null>(null)
```

## TypeScript

### Strict Types
- **Never use `any`** — use `unknown` and narrow with type guards
- Prefer `interface` for object shapes, `type` for unions/intersections
- Export shared types from `types.ts`

```tsx
// GOOD — type guard
function isImageAsset(a: Asset): a is ImageAsset {
  return a.type === 'image'
}

// BAD — any cast
const data = result as any
```

### Generic Components
- Use generics for reusable components that work with different data shapes

```tsx
// GOOD
interface ListProps<T> {
  items: T[]
  renderItem: (item: T) => React.ReactNode
  keyExtractor: (item: T) => string
}

function List<T>({ items, renderItem, keyExtractor }: ListProps<T>) {
  return <>{items.map(item => <div key={keyExtractor(item)}>{renderItem(item)}</div>)}</>
}
```

### Event Handlers
- Type event handlers explicitly, not with `any`

```tsx
// GOOD
function handleChange(e: React.ChangeEvent<HTMLInputElement>): void {
  setValue(e.target.value)
}

// BAD
function handleChange(e: any) {
  setValue(e.target.value)
}
```

## Functions & Cohesion

### The Golden Function Rule
A cohesive function:
- Does **one thing** at **one level of abstraction**
- **10 instructions or fewer** / **3 decisions or fewer** (guideline)
- Rarely exceeds 20 instructions or 6 decisions

### Extract Render Helpers
When JSX grows complex, extract named sub-components or render functions.

```tsx
// GOOD — extracted sub-component
function StatusBadge({ status }: { status: ListItem['status'] }) {
  const labels: Record<string, string> = {
    pending: 'Pending',
    active: 'Active',
    error: 'Failed',
  }
  return <span className={`status ${status}`}>{labels[status]}</span>
}

// BAD — inline conditional soup
{item.status === 'pending' && <><span className="spinner" />Pending</>}
{item.status === 'active' && 'Active'}
{item.status === 'error' && 'Failed'}
```

### Extract Business Logic
Move non-UI logic out of components into utility functions.

```tsx
// GOOD — testable pure function in utils/
function formatCount(value: number): string {
  if (Math.abs(value) >= 1e9) return `${(value / 1e9).toFixed(1)}B`
  if (Math.abs(value) >= 1e6) return `${(value / 1e6).toFixed(1)}M`
  if (Math.abs(value) >= 1e3) return `${(value / 1e3).toFixed(0)}K`
  return `${value.toFixed(0)}`
}

// BAD — formatting logic buried inside a component
const formatValue = useCallback((value: number) => {
  // 15 lines of formatting...
}, [config])
```

### No Duplicate Functions
If the same utility appears in multiple files, extract it to `utils/`.

```tsx
// BAD — formatValue duplicated in ItemCard.tsx, ItemModal.tsx, ItemTable.tsx
function formatValue(value: unknown): string { ... }

// GOOD — single source of truth
// utils/format.ts
export function formatCellValue(value: unknown): string { ... }
export function formatCount(value: number): string { ... }
```

## Documentation

### When to Use JSDoc
Use JSDoc for:
- **Exported utility functions** with non-obvious behavior
- **Custom hooks** — document params and return value
- **Complex type definitions** that need context

```tsx
/**
 * Pre-process markdown to wrap matched search terms in highlight
 * spans for interactive in-text references.
 */
function highlightSearchTerms(text: string, terms: string[]): string {
```

### When NOT to Use JSDoc
Don't use JSDoc when:
- Component name and props interface make purpose obvious
- It's a simple, self-explanatory function

```tsx
// NO JSDoc needed — obvious from name and types
function stripDraftMarkers(text: string): string {
  return text.replace(/\[DRAFT\]/g, '').trim()
}
```

### Inline Comments: Dos and Don'ts

**DO:**
- Comment when context is needed for a technical workaround
- Comment non-obvious business rules

**DON'T:**
- Comment out code — **delete it** (use version control)
- Write comments that describe what the code does
- Leave `console.log` statements — **remove them all**
- Use decorative section separators (e.g., `// -- Section ---`) — structure should be visible from function names and file organization, not inline banners

```tsx
// BAD — describes what code does
// Sort items by date descending
processed.sort((a, b) => bVal - aVal)

// BAD — console.log left in production
console.log('ItemTable props:', { viewType, config })

// GOOD — explains WHY (non-obvious business rule)
// Archived items still count toward the quota until the next billing cycle
const quotaUsed = items.filter(i => i.status !== 'deleted').length
```

## CSS Standards

### CSS Custom Properties
- Define all colors, spacing, and typography in `:root`
- Reference variables in component styles
- Never use hardcoded colors in component CSS

```css
/* GOOD */
.card-title {
  color: var(--text-primary);
  font-size: var(--font-sm);
}

/* BAD */
.card-title {
  color: #333333;
  font-size: 13px;
}
```

### CSS Organization
- **One CSS file per component** when the project grows large
- Use BEM-like naming: `.component-name`, `.component-name__element`, `.component-name--modifier`
- Keep global styles in `index.css` minimal — resets, variables, typography
- Component-specific styles in separate files or CSS modules

### No Inline Styles
- Avoid `style={{ ... }}` except for truly dynamic values (e.g., computed height)
- Chart library configuration objects are an acceptable exception

### Responsive Design
- Use relative units (`rem`, `em`, `%`) for spacing
- Use CSS custom properties for breakpoints
- Test at mobile, tablet, and desktop widths

## Error Handling

### Error Boundaries
- Wrap major UI sections in error boundaries
- Show a user-friendly fallback, not a blank screen
- Log errors for debugging

```tsx
// GOOD — graceful degradation
function ChartErrorBoundary({ children }: { children: React.ReactNode }) {
  return (
    <ErrorBoundary fallback={<div className="chart-error">Unable to render chart</div>}>
      {children}
    </ErrorBoundary>
  )
}
```

### Async Error Handling
- Always handle fetch errors with try/catch
- Show error state to the user — never silently fail
- Never swallow errors with empty catch blocks

```tsx
// GOOD
try {
  const response = await fetch('/api/data')
  if (!response.ok) throw new Error(`HTTP ${response.status}`)
  return await response.json()
} catch (error) {
  setError(error instanceof Error ? error.message : 'Request failed')
}

// BAD — silent failure
fetch('/api/data').then(r => r.json()).catch(() => {})
```

### No Console Statements in Production
- Remove all `console.log`, `console.warn`, `console.error` before merging
- Use structured error reporting for production diagnostics

## Testing (CRITICAL)

**"Code without tests is broken code, you just don't know it yet."**

### Testing Framework: Vitest + React Testing Library
- Use `vitest` (Vite-native, fast, Jest-compatible API)
- Use `@testing-library/react` for component tests
- Use `@testing-library/user-event` for interaction tests
- Install: `npm install -D vitest @testing-library/react @testing-library/jest-dom @testing-library/user-event jsdom`

### Test File Location
- Place tests next to the code: `ComponentName.test.tsx`
- Or in a mirrored `__tests__/` directory

### What to Test
- **Pure utilities**: Input/output (format functions, parsers, validators)
- **Custom hooks**: Via `renderHook` from testing library
- **Components**: Render with props, verify output, simulate interactions
- **Integration**: Key user flows (send message, receive response)

### Testing Principles: FIRST
- **Fast:** Tests should run in milliseconds
- **Independent:** Tests don't depend on each other
- **Repeatable:** Same results in any environment
- **Self-validating:** Boolean output (pass/fail)
- **Timely:** Write tests as you write code

### Test Structure
```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import CopyLinkButton from './CopyLinkButton'

describe('CopyLinkButton', () => {
  it('copies full URL to clipboard on click', async () => {
    const user = userEvent.setup()
    render(<CopyLinkButton linkUrl="/items/abc-123" />)

    await user.click(screen.getByText('Copy Link'))

    expect(screen.getByText('Copied!')).toBeInTheDocument()
  })

  it('shows the open-item link', () => {
    render(<CopyLinkButton linkUrl="/items/abc-123" />)

    const link = screen.getByText('Open Item')
    expect(link).toHaveAttribute('href', '/items/abc-123')
    expect(link).toHaveAttribute('target', '_blank')
  })
})
```

## Performance

### Avoid Unnecessary Re-renders
- Use `React.memo` for components that receive the same props often
- Use `useMemo` for expensive computations, not for trivial values
- Use `useCallback` for functions passed to memoized children
- Never define components inside other components

```tsx
// BAD — component re-created every render
function Parent() {
  const Child = () => <div>child</div>
  return <Child />
}

// GOOD — defined outside
function Child() {
  return <div>child</div>
}

function Parent() {
  return <Child />
}
```

### Lazy Loading
- Use `React.lazy` and `Suspense` for heavy components not needed on initial render
- Split code at route boundaries

### List Keys
- Always use stable, unique keys — never array indices for dynamic lists
- Index keys are acceptable only for static, never-reordered lists

```tsx
// GOOD — stable ID
{sessions.map(session => <Item key={session.id} session={session} />)}

// BAD — index key on dynamic list
{sessions.map((session, i) => <Item key={i} session={session} />)}
```

## Accessibility

### Semantic HTML
- Use `<button>` for clickable actions, not `<div onClick>`
- Use `<a>` for navigation links
- Use heading hierarchy (`<h1>` through `<h6>`) correctly

### ARIA Attributes
- Add `aria-label` to icon-only buttons
- Add `role` attributes when semantic HTML is insufficient
- Use `aria-live` for dynamic content updates

```tsx
// GOOD
<button aria-label="Close modal" onClick={onClose}>
  <svg>...</svg>
</button>

// BAD — no accessible name
<button onClick={onClose}>
  <svg>...</svg>
</button>
```

### Keyboard Navigation
- All interactive elements must be keyboard accessible
- Support Escape to close modals/overlays
- Support Tab navigation in logical order

## SVG Icons

### Extract Reusable Icons
- Define SVG icons as named components in `components/icons/` or a single `Icons.tsx`
- Never duplicate inline SVG across components

```tsx
// GOOD — reusable icon component
function CloseIcon({ size = 16 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none"
         stroke="currentColor" strokeWidth="2">
      <path d="M18 6L6 18M6 6l12 12" />
    </svg>
  )
}

// BAD — same SVG pasted in 5 files
<svg width="16" height="16" viewBox="0 0 24 24" fill="none"
     stroke="currentColor" strokeWidth="2">
  <path d="M18 6L6 18M6 6l12 12" />
</svg>
```

## Code Quality Checks

### Self-Describing Code
- Component names describe their purpose
- Props names describe their data
- Function names describe their action
- No abbreviations: `msg` → `message`, `btn` → `button`, `itm` → `item`

### Intention-Revealing Names
Names should reveal **why** it exists, **what** it does, **how** it's used.

```tsx
// GOOD
function getItemLabel(item: ListItem): string { ... }

// BAD
function getLbl(i: ListItem): string { ... }
```

### No Duplication (DRY)
- If the same logic appears in 2+ components, extract to a hook or utility
- If the same JSX pattern repeats, extract to a component

### Immutability
- Never mutate state directly — always create new objects/arrays
- Use spread syntax or `structuredClone` for updates

```tsx
// GOOD
setItems(prev => [...prev, newItem])

// BAD — mutation
items.push(newItem)
setItems(items)
```

## Quick Reference Checklist

Before committing code, verify:

- [ ] Code is formatted with `prettier`
- [ ] Passes `eslint` with no warnings
- [ ] Passes `tsc --noEmit` with no errors
- [ ] All components have typed `Props` interface
- [ ] No `any` types anywhere
- [ ] No `console.log` / `console.warn` / `console.error`
- [ ] No inline comments describing what code does
- [ ] No commented-out code
- [ ] No duplicate utility functions across files
- [ ] No component mixes unrelated concerns (length alone is not a reason to split)
- [ ] Functions have 10 instructions or fewer
- [ ] Custom hooks extracted for reused stateful logic
- [ ] Error states handled and displayed to user
- [ ] Interactive elements are keyboard accessible
- [ ] SVG icons extracted to reusable components
- [ ] Tests written for new functionality
- [ ] No hardcoded colors — CSS variables only

## Example: Good vs Bad

### BAD Example
```tsx
// Bad: 300+ lines, console.logs, any types, inline comments,
// duplicated formatValue, no error boundary
function ItemTable({ viewType, config, data }: any) {
  // Debug: log incoming props
  console.log('ItemTable props:', { viewType, config })

  // Sort data by value
  const sorted = [...data].sort((a, b) => b[config.sortKey] - a[config.sortKey])

  // Format the value for display
  const formatValue = (value: number) => {
    if (Math.abs(value) >= 1e6) return `${(value / 1e6).toFixed(1)}M`
    // ... 10 more lines
  }

  return (
    <div>
      {/* Render compact view */}
      {viewType === 'compact' && (
        <div className="compact">
          {/* 80 lines of row JSX */}
        </div>
      )}
      {/* Render detailed view */}
      {viewType === 'detailed' && (
        <div className="detailed">
          {/* 30 lines of row JSX */}
        </div>
      )}
      {/* ... more view types */}
    </div>
  )
}
```

### GOOD Example
```tsx
// Good: small, typed, no console, extracted helpers, single responsibility
import { formatCount } from '../utils/format'

interface ItemTableProps {
  viewType: ViewType
  config: ViewConfig
  data: Record<string, unknown>[]
}

function ItemTable({ viewType, config, data }: ItemTableProps) {
  const [showRaw, setShowRaw] = useState(false)
  const resolvedConfig = useResolvedColumns(config, data)
  const rows = useTableRows(data, resolvedConfig)

  if (rows.length === 0) {
    return <EmptyState />
  }

  return (
    <div className="item-table">
      <TableHeader
        title={config.title}
        showRaw={showRaw}
        onToggle={() => setShowRaw(prev => !prev)}
      />
      {showRaw
        ? <RawTable data={rows} formatValue={formatCount} />
        : <TableRenderer type={viewType} config={resolvedConfig} data={rows} />
      }
    </div>
  )
}

export default ItemTable
```

## Summary

When Claude Code writes React/TypeScript frontend code, it should:

1. **Think architecture first** — understand component responsibility before coding
2. **Write clean code immediately** — no technical debt
3. **Keep components readable** — extract a sub-component or a hook when one mixes unrelated concerns, not at a line count
4. **Use strict TypeScript** — no `any`, typed props, typed events
5. **Extract reusable logic** — hooks for state, utils for pure functions
6. **Remove all console statements** — never ship debug logging
7. **Never duplicate code** — DRY across components
8. **Handle errors gracefully** — error boundaries, fetch error states
9. **Test what matters** — utilities, hooks, component behavior
10. **Be consistent** — match existing code style

Remember: **Write code for humans first, machines second.**
