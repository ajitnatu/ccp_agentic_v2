---
name: find-code-context
description: Read-only source-code context identification for a change request. Find relevant files, functions, classes, callers, dependencies, state flows, and tests; produce a symbol-level context manifest without editing product code.
---

# Find code context for a change request

## Scope and input
Generic across projects. Requires the CR `changes/<CR-ID>/request.md`; consumes `affected-artifacts.md` if available. Uses repository-specific language/framework tools when available but does not assume a particular language, protocol, test framework, or CLI tool name.

## Restriction
Do not change source, tests, specifications, SDD, fixtures, configuration, documentation or user files. Only write `changes/<CR-ID>/code-context.md`. Read-only searches and views are allowed. Never treat a candidate function as confirmed without opening it.

## Procedure
1. Read the CR, acceptance criteria and affected-artifacts candidates; record HEAD SHA and dirty-state caveats. Identify requested behaviors, interfaces, state transitions and error paths.
2. Discover candidate files using repository tree, lexical searches (`rg`, `grep` or harness equivalent), filenames, code symbols and references. Use semantic search if available; do not rely solely on embedding similarity.
3. Open and inspect relevant definitions and nearby logic. Identify concrete functions/classes, line ranges, call sites, command/event dispatch, dependencies, data structures, mutable state, error handling, external interfaces and integration boundaries **as applicable**.
4. Expand the context graph at least one layer in directions justified by the CR: callers, callees, protocol/IO adapters, configuration and linked tests. Stop expansion when evidence indicates no plausible relationship; record unexplored edges and search limitations.
5. Inspect test cases, fixtures and test runner integration; identify existing coverage versus new acceptance criteria. Do not derive expected normative behavior from implementation bugs.
6. Rank code regions by `DIRECT_EDIT_CANDIDATE`, `DEPENDENCY_CONTEXT`, `TEST_CONTEXT`, `NO_CHANGE`, or `UNCERTAIN`. Note the difference between needed context and approved changes.
7. For each region record repository-relative path, verified symbol name, line range *at current HEAD*, related AC, why relevant, read priority, intended action (if tentative), evidence and confidence. Do not invent symbol names or line ranges. Mark uncertainties plainly.
8. Produce a concise, prioritized reading order for the future coding agent, preferably bounded code spans over dumping entire files. Include hidden coupling and potential missing modules.
9. Save only `changes/<CR-ID>/code-context.md`. Inform the coordinator of newly identified affected artifacts so it can reconcile `affected-artifacts.md`.

## Required report format
- CR ID, base revision, read-only status, search commands/methods.
- File/symbol table: `File | Symbol and lines | Role | Related AC | Evidence | Confidence | Read priority`.
- Dependency/call graph described textually, and tests/fixtures relevant to the CR.
- Proposed edit targets **versus** context-only code, with reasons.
- Context loading order for the coding agent; explicit gaps, ambiguity and stale-context risks.

## Completion
Symbol claims derive from actually inspected code and can be verified at the recorded Git revision. Report is not approval to edit. Any unresolved high-risk context is flagged.
