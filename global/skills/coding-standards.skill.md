# Coding Standards Skill

## Overview
This skill ensures Claude Code adheres to the project's coding standards when writing Python code. These standards prioritize clean, maintainable, testable code with minimal cognitive load.

**This skill is completely self-contained** - all necessary guidance is included directly. No external references are needed during coding.

## Core Philosophy

**"Write your code as if the next person to maintain it is a psychopath who knows your address"**

The goal is to write well-tested, easy-to-understand code with minimal cognitive load that is easily extensible and maintainable. Write simple code that altogether achieves complex behaviors.

**Readability comes first.** When two ways of writing something both work, pick the one that is easier to read. Simple beats clever. Where complexity is needed, put it behind a well-named function or class, so the caller reads the name and not the mechanism. Maintainability follows from readability.

## Golden Rules

### 1. Architecture First
Before writing any code, understand:
- What is the purpose and how will it achieve that goal?
- Which platform will the system run on?
- What 3rd party codebases or services will the project use?
- How will modules and services work with each other?
- What architecture will the project have?
- How will the codebase be tested and debugged?
- How might the project be extended or updated in the future?

### 2. Clean Code From the Get Go
Never merge poorly written code. Write the best code possible in the first pull request: **"Later equals never"** - LeBlanc's Law. This applies to the code your change writes or touches. Don't change code the task doesn't need; raise an improvement you notice elsewhere as a follow-up instead of adding it to the diff.

### 3. Be Consistent
Match the existing code style in the file you're editing. If they use spaces around operators, you should too. If their comments have boxes, yours should too.

Lay parallel things out the same way. The test folders mirror the source folders. Sibling layers use the same file split. A set of shared definitions moves together or stays together.

## Automation Standards

### Ruff (Formatting, Linting, Import Sorting)
- Use `ruff` as the single tool for formatting, linting, and import sorting
- **Line limit: 79 characters**
- Install: `pip install ruff`
- Format: `ruff format`
- Lint: `ruff check` (auto-fix: `ruff check --fix`)
- Configuration in `pyproject.toml`:

```toml
[tool.ruff]
line-length = 79
target-version = "py311"

[tool.ruff.lint]
select = [
    "E",    # pycodestyle errors
    "W",    # pycodestyle warnings
    "F",    # pyflakes (unused imports/vars, star imports)
    "I",    # isort (import sorting)
    "N",    # pep8-naming (CapWords classes, lower_case functions)
    "B",    # flake8-bugbear (mutable default args, assert False, etc.)
    "UP",   # pyupgrade (modern Python syntax)
    "SIM",  # flake8-simplify (unnecessary if/else, context managers)
    "C4",   # flake8-comprehensions (unnecessary list/dict calls)
    "C901", # mccabe complexity
    "ANN",  # flake8-annotations (type hints on all functions)
    "RET",  # flake8-return (unnecessary else after return)
    "ARG",  # flake8-unused-arguments
    "ERA",  # eradicate (commented-out code)
    "T20",  # flake8-print (no print statements)
    "FIX",  # flake8-fixme (flags TODO/FIXME/HACK)
    "BLE",  # flake8-blind-except (no bare except Exception)
    "PLR",  # pylint refactor (too many args/branches/statements)
    "PLW",  # pylint warnings (global statement, dangerous defaults)
    "TID",  # flake8-tidy-imports (ban certain imports)
    "RUF",  # ruff-specific rules
]
ignore = []

[tool.ruff.lint.mccabe]
max-complexity = 6  # ~3 decisions guideline, hard cap at 6

[tool.ruff.lint.pylint]
max-args = 5
max-branches = 6       # matches "rarely exceeds 6 decisions"
max-statements = 20    # matches "rarely exceeds 20 instructions"
max-returns = 4

[tool.ruff.lint.isort]
known-first-party = ["your_package"]

[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "all"
```

### Git Hooks (Pre-commit)
Implement pre-commit hooks that run:
- `ruff format` — format all Python files
- `ruff check` — lint and verify import sorting
- Ensures code meets minimum standards before commit

### CI
- Run unit tests on every pull request via your CI system (GitHub Actions, GitLab CI, Azure Pipelines, etc.)
- Ensures new features don't break existing code

## Project Structure

### README.md
**Every project must have a README.md file** that describes:
- Project purpose
- Basic functionality
- Setup instructions
- Usage examples

### Naming Conventions

| Type | Convention | Example |
|------|------------|---------|
| **Packages** | `lower_with_under` | `data_processing` |
| **Modules** | `lower_with_under` | `transform_data.py` |
| **Classes** | `CapWords` | `DataProcessor` |
| **Exceptions** | `CapWords` | `ValidationError` |
| **Functions** | `lower_with_under()` | `calculate_mean()` |
| **Constants** | `CAPS_WITH_UNDER` | `MAX_RETRY_COUNT` |
| **Instance Variables** | `lower_with_under` | `user_count` |
| **Method Names** | `lower_with_under()` | `process_data()` |
| **Parameters** | `lower_with_under` | `file_path` |
| **Local Variables** | `lower_with_under` | `temp_result` |

**Protected/Internal:** Prefix with `_` (e.g., `_internal_method()`, `_PrivateClass`)

## Code Organization

### Packages
- Group modules concerning a single area of functionality
- Sub-packages provide more specific functionality
- **Always include `__init__.py`** (unless it's a namespace package)

### Modules
- Wrap functions or classes related to a single concept
- **Readability sets a module's size, not a line count.** Type hints and the formatter spread code over more lines, so a count measures formatting as much as content.
- Split a module when its length makes it hard to read: it mixes unrelated responsibilities, or a change would add one more job to a module that already does several. Split by responsibility, and say which functions move where.

### Classes

#### When to Use Classes
- For data structures that need special functionality
- Useful for data containers
- **Not always the simplest solution** - avoid overuse

#### Clean `__init__()` Functions
- `__init__()` should **only declare variables**
- No complex functionality in `__init__()`
- Declare all variables the class may use, even if not in parameters

```python
# GOOD
class DataProcessor:
    def __init__(self, config: dict):
        self.config = config
        self.results = []  # Declare even if not in params
        self.processed_count = 0
    
    def process(self):
        # Actual functionality here
        pass

# BAD
class DataProcessor:
    def __init__(self, config: dict):
        self.config = config
        self.validate_config()  # ❌ Functionality in __init__
        self.load_data()        # ❌ Side effects in __init__
```

#### Composition Over Inheritance
- **Avoid inheritance** - it leads to tight coupling and complexity
- Use composition instead
- Prefer **Protocols** over Abstract Base Classes (ABCs)

```python
# GOOD - Composition
class DataProcessor:
    def __init__(self, validator: Validator, transformer: Transformer):
        self.validator = validator
        self.transformer = transformer

# BAD - Inheritance
class DataProcessor(BaseProcessor, ValidatorMixin, TransformerMixin):
    pass
```

#### Static Methods for Testing
- Put data-wrangling/testable code in protected static methods
- Makes unit tests extremely simple without mocking

```python
class DataProcessor:
    @staticmethod
    def _clean_string(value: str) -> str:
        """Easy to unit test without class instantiation"""
        return value.strip().lower()
    
    def process(self, data: str) -> str:
        return self._clean_string(data)
```

#### Use Dataclasses
- Use `@dataclass` by default for data containers
- Only use `attrs` if there's a specific reason
- Dataclasses are cleaner than manual `__init__` definitions

```python
from dataclasses import dataclass

@dataclass
class User:
    name: str
    email: str
    age: int = 0
```

## Functions & Cohesion

### The Golden Function Rule
A cohesive function:
- Does **one thing** at **one level of abstraction**
- **≤ 10 instructions** or **≤ 3 if statements** (guideline, not hard rule)
- Rarely exceeds 20 instructions or 6 decisions

```python
# GOOD - Cohesive function
def calculate_discount(price: float, discount_percent: float) -> float:
    """Single purpose, single abstraction level"""
    return price * (1 - discount_percent / 100)

# BAD - Multiple things, multiple abstraction levels
def process_order(order: dict) -> None:
    # Validates
    if not order.get('items'):
        raise ValueError("No items")
    
    # Calculates
    total = sum(item['price'] for item in order['items'])
    
    # Sends email
    send_email(order['customer'], f"Total: ${total}")
    
    # Updates database
    db.update(order['id'], total)
```

### Function Length
- **Guideline: ~10 instructions, 3 decisions**
- The linter enforces the upper limit (20 statements, 6 branches). Below that, judge a function by whether it reads as one thing, not by its count
- Shorter functions = easier to understand, easier to test

### Avoid Close Coupling
Close coupling is when code is aware of too much internal workings of other code. This prevents:
- Extensibility
- Easy testing  
- Maintainability
- Adds high cognitive load

## Documentation

### Docstrings vs. Inline Comments

#### When to Use Docstrings
Use docstrings for:
- **APIs** (always document APIs)
- **Complex algorithms** that need explanation
- **Functions hard to explain** from name alone
- Functions where context is truly needed

Use **Google-style docstrings** (recommended standard). A docstring is one line or complete:

- **One line** when the name, the types and that line say everything.
- **Complete** once it runs past one line: `Args:` for every parameter, `Returns:` for a
  return value, `Raises:` for each exception a caller should handle, and `Attributes:` for
  a dataclass. Never a partial set, such as `Raises:` alone.
- A route handler's docstring is the endpoint's OpenAPI description, so it has no `Args:`.

```python
def runge_kutta_fourth_order(
    x_init: float, y_init: float, x_calc: int, n_steps: int
) -> list[float]:
    """Runge Kutta Fourth Order Algorithm.
    
    Find the initial-value for eq dy/dx = x + y
    
    Args:
        x_init: Initial value of x
        y_init: Initial value of y
        x_calc: Calculation point
        n_steps: Number of steps
    
    Returns:
        Evaluation of dy/dx at x_calc
    
    Example:
        >>> runge_kutta_fourth_order(0.4, 0.6, 1, 3)
        [0.432, 0.544, 0.563]
    """
    # Implementation
```

#### When NOT to Use Docstrings
Don't use docstrings when:
- Function name and type hints make it obvious
- It's a simple, self-explanatory function

```python
# NO docstring needed - obvious from name and types
def add_two_numbers(number1: int, number2: int) -> int:
    return number1 + number2
```

#### Inline Comments: Dos and Don'ts

**DO:**
- Fix your `TODO` comments - don't leave them littered
- Comment when context is needed for technical nuance (e.g., "Bug in external lib requires this workaround")

**DON'T:**
- Comment out code - **delete it** (use version control)
- Write comments that just describe what code does (code should be self-explanatory)
- Leave comments that will age out of sync with code
- Refer to a ticket or a design page in a comment or docstring. The reason has to stand on its own: the ticket closes and the page moves, and the code stays
- Use decorative section separators (e.g., `# -- Section Name ---`) — structure should be visible from function names and file organization, not inline banners

**Why avoid inline comments:**
1. Code should be self-explanatory
2. Comments become outdated and misleading
3. IDEs show docstrings when hovering - not inline comments

## Static Typing

**Always use type hints:**
- Improves readability and maintainability
- Converts runtime errors to build-time errors (with type checker)
- Ensures correct variables are passed

```python
# GOOD
def calculate_total(prices: list[float], tax_rate: float) -> float:
    return sum(prices) * (1 + tax_rate)

# BAD
def calculate_total(prices, tax_rate):
    return sum(prices) * (1 + tax_rate)
```

## Coding Best Practices

### Global Variables and Constants
- **Avoid global variables** - they can change module behavior during import
- **Use module-level constants** for magic numbers/strings
- Name constants with `CAPS_WITH_UNDER`
- Declare constants at beginning of module
- Consider using `Enum` for related constants (Enums are immutable)

```python
# GOOD - Module constants
MAX_RETRY_COUNT = 3
DEFAULT_TIMEOUT = 30
API_BASE_URL = "https://api.example.com"

# BETTER - Enum for related constants
from enum import Enum

class Status(Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
```

### Generators and List Comprehensions

#### List Comprehensions
- Use for simple transformations only
- Each portion must fit on one line: mapping, `for` clause, filter
- **Avoid multiple** `for` clauses or `filter` expressions - use loops instead

```python
# GOOD - Simple, readable
fruits = [item for item, cat in shopping_list.items() if cat == "fruit"]

# BAD - Too complex
result = [
    process(x, y) 
    for x in list1 if x > 0
    for y in list2 if y < 10
    if combine(x, y)
]  # Use a loop instead!
```

#### Generators
- Use when dealing with large datasets
- Better memory efficiency than lists
- Simpler than creating custom iterator classes

### Conditional Expressions
- Use Python's ternary operator for simple one-liners
- For complex conditions, use full `if` statement

```python
# GOOD - Simple ternary
result = "positive" if value > 0 else "negative"

# BAD - Complex ternary (use full if statement)
result = "high" if value > 100 else "medium" if value > 50 else "low"
```

### Lambda Functions
- **Only use for obvious one-liners**
- Harder to read and debug than named functions
- No names means harder stack traces
- Limited to single expression

```python
# GOOD - Obvious what it does
sorted_data = sorted(items, key=lambda x: x.price)

# BAD - Not obvious, needs comment
process = lambda a, b: a * b  # Multiplies two numbers ❌
```

### Mutable Default Arguments
**NEVER use mutable objects as default arguments!**

```python
# BAD - Default list is shared across calls!
def add_item(item: str, items: list[str] = []) -> list[str]:
    items.append(item)
    return items

# GOOD - Use None and create new list
def add_item(item: str, items: list[str] | None = None) -> list[str]:
    if items is None:
        items = []
    items.append(item)
    return items
```

### Use Implicit False
Python treats empty values as `False`: `0`, `None`, `[]`, `{}`, `''`

```python
# GOOD - Pythonic
if not my_list:
    print("List is empty")

if user_name:
    greet(user_name)

# BAD - Unnecessarily explicit
if len(my_list) == 0:
    print("List is empty")

if user_name is not None and user_name != "":
    greet(user_name)
```

**Special cases:**
- Use `is` or `is not` for singletons like `None`
- Be careful with integers (distinguish `0` from `None`)
- Note: `"0"` (string) evaluates to `True`

```python
# GOOD - Explicit None check
if value is not None:
    process(value)

# GOOD - Integer comparison
if count == 0:  # Don't use "if not count" for integers
    initialize()
```

## Testing (CRITICAL)

**"Code without tests is broken code, you just don't know it yet."**

### Testing Principles: FIRST
- **Fast:** Tests should run quickly
- **Independent:** Tests don't depend on each other
- **Repeatable:** Same results in any environment
- **Self-validating:** Boolean output (pass/fail)
- **Timely:** Write tests as you write code

### Testing Guidelines
- Start with testing, even on existing projects
- Write testable code
- Test edge cases and boundaries
- **Test failures, not just success paths**
- Focus on testing a simple concept per test
- Use few assert statements per test

### Tests That Prove Something
- **See a new test fail before trusting it.** Take out the fix or the guard, run the test, and put it back. A test that passes against the unfixed code proves nothing
- **Mutation-check a query's `ORDER BY` and filters.** An integration test can pass with the clause removed, because an index already returns the rows in that order. Remove the clause and see a test fail. If none can, assert on the statement itself
- **A branch that exists only in SQL gets an integration test against a real database:** a race, a lock, a conditional insert. A mocked session can't run it
- **Assert payloads and whole bodies,** not only names, counts or one field
- **A fixture that builds the schema from the same constant the test loops over can't catch drift.** Let the fixture run the migrations
- **Never turn a red run green by deselecting or skipping tests.** A skip needs a reason that still holds, such as missing credentials. When the reason goes away, the test runs again

### Test-Driven Development (TDD)
When time permits, use TDD cycle:
1. **Red:** Write a failing test
2. **Green:** Write code to pass the test
3. **Refactor:** Improve code quality immediately

## Python Traps: Validation Errors and Logging

These apply to Python with pydantic and the standard `logging` module.

- **A validation error quotes its input.** Logging the error then writes user text or secrets into the log. Put `hide_input_in_errors=True` on every model whose validation errors are logged
- **A settings model with a model-level validator needs it too,** or a start-up error prints the secrets
- **The model setting doesn't reach the framework's own error list.** A request-validation handler logs each error's `loc` and `msg` only
- **A leak test uses a short input.** pydantic keeps only the head and tail of a long `input_value`, so a test built from a realistic body passes without the fix. A truncated fragment in the log is still a leak
- **An `extra` key must not reuse a `LogRecord` attribute name** such as `created`, `name` or `message`. The logging call raises `KeyError`

## Code Quality Checks

### Self-Describing Code
- Code should be self-explanatory
- Use good naming conventions
- Break down code into small functions
- Minimize need for comments

### Intention-Revealing Names
Names should reveal:
- **Why it exists**
- **What it does**
- **How it's used**

```python
# GOOD
def calculate_employee_monthly_salary(employee: Employee) -> float:
    return employee.annual_salary / 12

# BAD
def calc(e):  # What does this calculate? What is e?
    return e.s / 12
```

### Avoid Disinformation
- No single-character names (except loop indices `i`, `j`)
- Avoid noisy prefixes: `InfoData`, `TheAccount`, `DataObject`
- Don't use similar names for different purposes:
  - `add_response()` vs `add_database()` doing different things
- If named `account_list`, it **must be a list**
- **Say exactly which thing is meant:** `message_record`, not `record` or `item`, where the code holds several kinds
- **Never name a vendor or an implementation the code doesn't depend on:** `object_store`, not the vendor's product name
- **Use one domain word in every layer.** If the front end and the API say `chat`, the service and the table don't say `conversation`

### No Duplication (DRY)
**Don't Repeat Yourself:**
- Duplication leads to bugs and inefficiency
- Convert repeated code to functions
- Keep code concise

### Function Length Revisited
- **Functions should do ONE thing**
- Do it well, do it only
- Avoid side effects (hidden functionality)
- If a long function is hard to read or to modify, break it up. Its line count alone is not the reason

## Versioning

### Version Control Basics
- **Push code every day** for backups
- **Commit frequently** with meaningful messages
- **Never commit:**
  - Data files
  - Sensitive passwords (use environment variables)
  - IDE configuration (use `.gitignore`)

### Version Control Standards
- Use version control for all non-ad-hoc code
- Implement a pull/merge request workflow
- Code review before merge
- Use semantic commit messages

## When Working on Existing Code

### Standardizing Existing Projects
- **Match existing code style first**
- If code doesn't meet standards, refactoring is a **separate task**
- Never mix feature additions with style refactoring
- Assess codebase before applying automated formatting

### Consistency is Key
Take time to look at surrounding code:
- Match their spacing, operators, formatting
- Match their comment style
- Match their naming conventions
- **Avoid drastically different style** - it breaks reader rhythm

## Quick Reference Checklist

Before committing code, verify:

- [ ] Code is formatted with `ruff format` (79 char limit)
- [ ] Passes `ruff check` (linting + import sorting)
- [ ] All functions have type hints
- [ ] Function names reveal intent
- [ ] No functions exceed ~10 instructions or 3 decisions
- [ ] No module mixes unrelated responsibilities (length alone is not a reason to split)
- [ ] Tests written for new functionality
- [ ] Each new test was seen failing without the change
- [ ] No commented-out code
- [ ] No global variables (only constants)
- [ ] No mutable default arguments
- [ ] Docstrings for complex/API functions only, each one line or complete
- [ ] README.md updated if needed
- [ ] No data or passwords committed

## Example: Good vs Bad

### BAD Example
```python
# Bad: Too long, multiple responsibilities, no types, poor naming
def process(d):
    # validate
    if not d:
        return None
    if 'id' not in d:
        return None
    
    # calculate
    x = 0
    for i in d['items']:
        if i['type'] == 'A':
            x += i['price'] * 1.1
        else:
            x += i['price']
    
    # save
    db.save({'id': d['id'], 'total': x})
    
    # notify
    send_email(d['email'], f"Total: {x}")
    
    return x
```

### GOOD Example
```python
# Good: Single responsibility, typed, clear names, testable
from dataclasses import dataclass

@dataclass
class OrderItem:
    item_type: str
    price: float

@dataclass  
class Order:
    order_id: str
    customer_email: str
    items: list[OrderItem]

def calculate_item_price(item: OrderItem) -> float:
    """Apply type-specific pricing logic."""
    multiplier = 1.1 if item.item_type == 'A' else 1.0
    return item.price * multiplier

def calculate_order_total(items: list[OrderItem]) -> float:
    """Calculate total price for all items."""
    return sum(calculate_item_price(item) for item in items)

def process_order(order: Order) -> float:
    """Process order: calculate total, save, and notify customer."""
    if not order.items:
        raise ValueError("Order has no items")
    
    total = calculate_order_total(order.items)
    _save_order(order.order_id, total)
    _notify_customer(order.customer_email, total)
    
    return total

def _save_order(order_id: str, total: float) -> None:
    """Save order to database."""
    db.save({'id': order_id, 'total': total})

def _notify_customer(email: str, total: float) -> None:
    """Send order confirmation email."""
    send_email(email, f"Order total: ${total:.2f}")
```

## Summary

When Claude Code writes Python code, it should:

1. **Think architecture first** - understand before coding
2. **Write clean code immediately** - no technical debt
3. **Keep functions small and cohesive** - one thing, well
4. **Use clear, intention-revealing names** - no abbreviations
5. **Add type hints everywhere** - improve maintainability  
6. **Write tests** - code without tests is broken code
7. **Avoid inheritance** - prefer composition and protocols
8. **Use dataclasses** - for clean data structures
9. **Document APIs** - but let code be self-documenting otherwise
10. **Be consistent** - match existing code style

Remember: **Write code for humans first, machines second.**
