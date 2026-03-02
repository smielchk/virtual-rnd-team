# opencode Recipes & Best Practices

## Standard Workflows (AI-IDE)

### 1. New Feature Development (Strict BA/SA Compliance)
**When to use**: Whenever implementing a new feature based on analyst and architect documents.
**Prompt Template**: 
> "Read the Business Analyst (BA) requirements in `.staging/` (e.g., `PRD.md`) and the System Architect (SA) design in `.staging/` or `docs/`. Strictly follow their specifications to implement the feature. Write comprehensive unit and E2E tests in the `tests/` directory. Ensure the new code does not break any existing tests."
**Goal**: Ensuring `opencode` reads the exact requirements before touching code, and generates the required tests alongside the implementation.

### 2. E2E and Unit Test Generation
**When to use**: When tests are missing or coverage is low.
**Prompt Template**: 
> "Review the current implementation in `src/`. Based on the original requirements in `.staging/`, write comprehensive `pytest` (or `jest`) unit tests and E2E tests to cover all edge cases. Ensure 100% pass rate."
**Goal**: Forcing the AI-IDE to focus solely on quality assurance and coverage.

### 3. Code Refactoring (Legacy Protection)
**When to use**: Improving code quality without changing behavior.
**Prompt Template**: 
> "Refactor module [Y] to improve readability and performance. DO NOT change the external API or behavior. Run existing tests to guarantee no regressions."
**Goal**: Safe, non-destructive improvements.

## Configuration
- Always run `opencode run` from the **project root** (`${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/`).
- Default Model: `opencode/kimi-k2.5-free` or another capable model.
