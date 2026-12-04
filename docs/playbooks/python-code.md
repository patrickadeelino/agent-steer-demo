# Writing Python code

## Data classes

- Declare classes that only hold data as `@dataclass(frozen=True, slots=True)`.
  Drop `frozen` only when the object must change after creation.

## Conditions and nesting

- Do not chain three or more conditions with `and`/`or` in one expression. Use one
  `if` per condition with an early return, so each line answers one question.
- Ending with `if cond: return False` followed by `return True` is the house style;
  Ruff's SIM103 is off for this reason. Do not fold it into `return not cond`.
- Keep nesting at two blocks at most (`if`, `for`, `while`, `with`, `try` all
  count). Not enforced by a tool; prefer an early return or a small function.
