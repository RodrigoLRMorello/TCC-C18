---
name: update-project-website
description: Maintain, generate, audit, and validate the TCC-C18 static HTML documentation under website/ by synchronizing it with repository READMEs, Markdown documentation, and verified implementation state. Use when asked to create, update, refresh, reconcile, expand, redesign, or review the project website, its navigation, or website/assets/docs.css.
---

# Update Project Website

Maintain `website/` as the comprehensive, readable HTML view of the TCC-C18 project. Keep it self-contained enough for readers to understand the project without reading the Markdown sources, while preserving those sources as the authority for project facts and decisions.

## Contracts

- Treat the current user request and every applicable `AGENTS.md` as binding instructions.
- Treat root and component `README*.md` files plus `docs/**/*.md` as the source of truth for the research scope, methodology, decisions, plans, and reported progress. Include uncommitted and untracked documentation in the current worktree.
- Use code, tests, configuration, scripts, schemas, and generated data only to verify implemented behavior and current operational state. Do not let implementation evidence silently override a documented methodological decision.
- Treat existing files under `website/` as the presentation target and design baseline, not as an independent factual source.
- Distinguish explicitly between `implemented`, `approved`, `planned` or `proposed`, `pending`, `blocked`, and `deprecated`. Never present a proposal or plan as completed work.
- Do not invent missing facts, infer approval, or resolve contradictions alone. Isolate the conflict, continue any unblocked work, and ask the user to choose between at least two concrete resolutions when a material decision is required.
- Preserve unrelated staged, unstaged, and untracked changes. Never revert or overwrite work merely because it predates the current task.
- Modify Markdown sources, code, data, the dashboard, or repository configuration only when the user explicitly includes them in scope. Do not commit changes unless explicitly requested.
- Write repository artifacts in English unless the user explicitly requests another language.

## Workflow

### 1. Establish scope and worktree state

1. Read all applicable repository instructions.
2. Inspect `git status --short --untracked-files=all`, staged diffs, and unstaged diffs before editing.
3. Determine whether the request is to generate, synchronize, audit, redesign, or validate the website. An audit or review request is read-only unless the user also asks for changes.
4. Record which existing changes must be preserved and which files the request authorizes changing.

### 2. Build the source inventory

1. Discover tracked sources with `git ls-files` and supplement them with untracked files from `rg --files` and Git status.
2. Review the relevant root READMEs, component READMEs, and Markdown files under `docs/`. Exclude skill instructions, editor metadata, caches, generated build output, and unrelated archival material unless the task requires them.
3. Inspect relevant code, tests, configuration, scripts, schemas, and data outputs to verify claims about what currently exists or runs.
4. Inspect `website/README.md`, every affected HTML page, shared assets, page navigation, and cross-links.
5. Use diffs and modification context to prioritize recently changed sources, but do not skip older sources needed to understand or qualify those changes.

### 3. Reconcile facts before writing

Create a working claim map with, at minimum:

- the claim or topic;
- its authoritative source path;
- its status: implemented, approved, planned, pending, blocked, or deprecated;
- implementation evidence when the claim describes current behavior;
- the HTML page and section that should present it.

Apply these rules:

- Use documentation authority for intended methodology, experiment rules, accepted decisions, and plans.
- Use repository evidence for implemented components, actual interfaces, file locations, commands, inputs, outputs, and current operational progress.
- When documentation and implementation disagree, describe the discrepancy to the user instead of choosing one silently. Do not change the source documentation as a side effect of updating HTML.
- Preserve exact identifiers such as file paths, command names, formulas, tool names, and commit SHAs.
- Retain important existing website claims only when they remain traceable to an authoritative source or verified repository evidence.

### 4. Design the information architecture

Prefer updating an existing page when its purpose already covers the topic. Create a new page only when the subject is substantial enough to remain independently useful.

Ensure the website collectively explains:

- project motivation, objective, hypothesis, and scope;
- terminology and theoretical background needed by the reader;
- architecture, responsibilities, inputs, processing, outputs, and data flow;
- methodology, experimental rules, evaluation metrics, and integrity controls;
- approved decisions and their rationale;
- implemented work and verifiable current state;
- plans, pending decisions, blockers, risks, and next steps;
- links between related pages and relevant repository sources.

Keep each page self-contained. Synthesize the sources into explanations rather than copying Markdown mechanically. Avoid needless duplication across pages; summarize shared context and link to the page containing the deeper explanation.

When adding or removing a page, update the global page navigation in every HTML file and update `website/README.md` if its page inventory or entry-point guidance changes.

### 5. Preserve the visual system

- Keep the site static and directly viewable when the repository root is served over HTTP.
- Prefer semantic HTML, centralized styles in `website/assets/docs.css`, and minimal vanilla JavaScript.
- Reuse the existing layout, typography, color system, cards, callouts, tables, navigation, and theme behavior before introducing new patterns.
- Keep the design simple, calm, readable, and responsive. Use visual hierarchy to support comprehension rather than decoration.
- Maintain keyboard navigation, visible focus states, sufficient contrast, descriptive link text, meaningful headings, table headers, and appropriate ARIA attributes.
- Avoid external frameworks, build steps, remote fonts, CDN dependencies, and gratuitous animation unless the user explicitly approves them.
- Use diagrams, tables, timelines, and status indicators only when they materially clarify relationships or progress. Provide a textual explanation alongside any important visual.

### 6. Edit conservatively

1. Make the smallest coherent set of changes that fully synchronizes the requested scope.
2. Keep navigation order and labels consistent across pages. Mark exactly one current page with `aria-current="page"`.
3. Preserve shared theme initialization and theme-toggle behavior.
4. Use repository-relative links and escape technical content correctly in HTML.
5. Add links to authoritative repository sources where useful for traceability, without forcing the reader to leave the HTML to understand the topic.
6. Never erase nuanced decisions, caveats, blockers, or negative results merely to shorten the page.

## Validation

Perform validation proportional to the changes and report every check actually run.

### Factual validation

- Recheck every new or materially changed claim against its source.
- Confirm that status labels match both the documentation and implementation evidence.
- Search for stale terminology, superseded decisions, conflicting numbers, broken path names, and accidental statements that planned work is implemented.
- Confirm that all relevant source changes in the requested scope are represented somewhere in the website.

### Structural validation

- Parse or lint affected HTML when a suitable local tool exists.
- Check local `href` and `src` targets, same-page and cross-page fragments, duplicate IDs, document titles, language and viewport metadata, heading order, and navigation consistency.
- Confirm that every page references the shared stylesheet and that new pages are reachable from the global navigation.
- Do not install new dependencies without permission. Use existing repository checks or standard-library validation when possible.

### Visual validation

- Render every affected page at desktop and narrow mobile widths when browser or rendering tools are available.
- Inspect overflow, wrapping, spacing, tables, cards, navigation, focus visibility, contrast, light and dark themes, and long technical identifiers.
- Fix visible regressions and repeat the render. If rendering is unavailable, state that visual validation was not performed.

### Diff validation

- Review `git diff`, `git diff --cached`, and final Git status.
- Confirm that only authorized files changed and that pre-existing changes remain intact.
- Do not stage or commit unless the user explicitly requests it.

## Handoff

Report:

- HTML and style files created or updated;
- authoritative sources consulted;
- important content/status changes reflected in the website;
- validation performed and its result;
- unresolved documentation/code conflicts or decisions requiring the user;
- any validation that could not be performed.

Do not claim that the website is synchronized or visually verified unless the corresponding checks completed successfully.
