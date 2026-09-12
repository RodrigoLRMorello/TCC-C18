---
name: project-coding-standards
description: Write, modify, refactor, or review Python, Java, JavaScript, HTML, and CSS code in TCC-C18 while preserving repository contracts, established conventions, minimal scope, deterministic behavior, and verifiable quality. Do not use for documentation-only or research-writing tasks.
---

# Project Coding Standards

Keep code changes in TCC-C18 consistent, small, and demonstrably correct. Apply
these rules together with the closest `AGENTS.md`, component documentation, and
any more specific skill. The user's explicit request and documented
methodological decisions remain authoritative.

## Establish the contract

Before editing code:

1. Read the instructions and documentation that govern the affected component.
2. Inspect its existing code, tests, configuration, and working-tree changes.
3. State the behavior to preserve or change and how it can be verified.
4. Distinguish implemented behavior from proposed or planned behavior.
5. If a material design or methodology decision is missing, present at least
   two concrete alternatives and ask the user instead of choosing silently.

Do not modify unrelated files, install dependencies, change public contracts,
or commit unless the user explicitly includes that action in scope.

## Shared coding rules

- Prefer the smallest change that completely satisfies the requested behavior.
- Preserve existing public interfaces, data contracts, and output formats unless
  the requested change requires modifying them.
- Keep orchestration, external I/O, parsing, validation, and domain calculations
  separable. Prefer pure functions for transformations and calculations.
- Reuse one canonical implementation of each rule. Do not duplicate validation,
  normalization, ordering, or metric logic across entry points.
- Validate external input at the boundary. Reject unknown or malformed values
  with specific, actionable errors rather than silently coercing them.
- Make output deterministic: define ordering and tie-breaking explicitly, and
  never depend on set iteration, filesystem order, locale, or implicit timezone.
- Use explicit UTF-8 encoding, delimiters, timezone handling, and filesystem
  paths whenever they affect persisted evidence.
- Preserve original error causes and native evidence. Catch broad exceptions
  only at an intentional process or batch boundary, and document why processing
  may continue there.
- Pass subprocess arguments as an argument vector, set relevant timeouts, check
  exit status, and never interpolate unvalidated values into a shell command.
- Never expose credentials, tokens, or sensitive environment values in logs,
  errors, fixtures, or committed files.
- Avoid speculative abstractions, compatibility layers, feature flags, and
  infrastructure that the current requirement does not need.
- Remove dead code instead of commenting it out. Comments explain rationale,
  constraints, or non-obvious invariants rather than restating the code.
- Keep identifiers, code comments, filenames, and user-facing technical messages
  in English unless a specific artifact requires another language.

Use `kebab-case` for project-level directories and non-importable project
artifacts. Use the language's required naming convention where `kebab-case`
would be invalid or harmful; in particular, Python packages and modules use
`snake_case`.

## Python

- Use the Python version declared by the affected component. Do not introduce
  syntax or dependencies incompatible with it.
- Follow PEP 8 and the formatting already established in the component: four
  spaces, ordered imports, double-quoted strings, and readable line wrapping.
- Use `snake_case` for modules, functions, methods, and variables;
  `PascalCase` for classes; and `UPPER_SNAKE_CASE` for constants.
- Add precise type annotations to public and non-trivial functions. Prefer
  concrete types over `Any`; reserve `Any` for genuinely untyped boundaries.
- Prefer `pathlib.Path` for filesystem operations and timezone-aware datetimes
  for persisted or compared timestamps.
- Use immutable data structures, such as frozen dataclasses, when a value is a
  fixed record or contract rather than mutable state.
- Keep CLI parsing and exit-code translation at the boundary. Domain functions
  return values or raise meaningful exceptions; they do not terminate the
  process directly.
- Use the test framework already established by the component. The current
  repository-screening package uses `unittest`; do not mix frameworks within a
  component without an explicit decision.

## JavaScript

- Preserve the dependency-free static frontend unless a dependency or framework
  is explicitly authorized.
- Use `const` by default, `let` only for reassignment, and never `var`.
- Follow the existing style: two-space indentation, double-quoted strings, and
  semicolons.
- Keep data parsing and transformation independent from DOM updates when
  practical. Make asynchronous failures visible and actionable.
- Prefer safe DOM APIs such as `textContent`. Escape untrusted data before any
  intentional HTML interpolation.
- Use `camelCase` for variables and functions, `PascalCase` for classes, and
  `UPPER_SNAKE_CASE` for constants.

## Java

- Follow the Java version and Maven or Gradle configuration of the affected
  component. Do not introduce a second build system or testing framework.
- Use four-space indentation, braces for control-flow bodies, explicit imports,
  and no wildcard imports.
- Use `lowerCamelCase` for variables and methods, `UpperCamelCase` for classes
  and interfaces, and `UPPER_SNAKE_CASE` for constants.
- Keep production classes focused and prefer immutable values where practical.
  Validate data at integration boundaries rather than spreading defensive
  checks throughout domain calculations.
- Use the testing conventions already present in the target project or fixture.
  Do not mix JUnit and TestNG without an explicit requirement.
- Keep fixture code minimal but realistic. Do not weaken, delete, or fabricate
  tests merely to make a research tool appear compatible.

## HTML and CSS

- Use semantic HTML, meaningful heading order, explicit labels, keyboard
  accessibility, visible focus states, and ARIA only when native semantics are
  insufficient.
- Preserve the existing separation of HTML, CSS, and JavaScript; avoid inline
  styles and scripts unless the surrounding artifact already requires them.
- Reuse design tokens and CSS custom properties before adding literal colors or
  repeated dimensions.
- Use `kebab-case` for CSS class names. Keep selectors local and avoid specificity
  escalation that makes components difficult to override.
- Verify responsive behavior, overflow, contrast, and both supported themes when
  changing presentation code.

For work under `website/`, also follow the repository's
`update-project-website` skill because it defines documentation authority,
status language, navigation, accessibility, and visual validation.

## Component boundaries

- Treat `tools/repository-screening/` as auxiliary screening code. Do not place
  temporal-analysis experiment implementation there.
- Treat `tools/temporal-analysis/` and its CLI as planned until implementation
  evidence exists. When working on it, read the temporal-analysis proposal and
  implementation plan and preserve their adapter, artifact, integrity, retry,
  and testing contracts.
- Do not change a documented research decision merely to simplify code or make
  a test pass. Surface the conflict and request a decision.

## Tests and verification

- Add or update tests for every observable behavior change. A bug fix includes a
  regression test that fails for the original defect.
- Cover the normal path, relevant boundary values, malformed input, failure
  behavior, and determinism where they are part of the contract.
- Mock external systems at their boundaries. Prefer temporary directories and
  small deterministic fixtures over repository-wide mutable test data.
- Test outcomes and invariants rather than private implementation details or
  exact incidental wording.
- Run the narrowest relevant checks first, followed by the documented component
  test suite when practical. Do not claim a formatter, linter, type checker, or
  test passed unless that command actually ran successfully.
- Do not install a missing quality tool without permission. Report the missing
  check and continue with the checks already available in the repository.
- Inspect the final diff for unrelated changes and run `git diff --check`.

## Completion report

Report:

- files changed and the behavior implemented;
- verification commands and their results;
- checks not run and why;
- assumptions, remaining risks, and decisions still required;
- whether any result remains proposed, partial, blocked, or unverified.

Do not stage or commit unless explicitly requested.
