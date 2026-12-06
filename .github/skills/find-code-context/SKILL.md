---
name: find-code-context
description: Read-only source-code context identification for a change request. Find relevant files, functions, classes, callers, dependencies, state flows, and tests; produce a human-readable report and minimal machine-readable code-location index without editing product code.
---

# Find code context for a change request

## Scope and input
Generic across projects. Requires the CR `changes/<CR-ID>/request.md`; consumes `affected-artifacts.md` if available. Uses repository-specific language/framework tools when available but does not assume a particular language, protocol, test framework, or CLI tool name.

## Restriction
Do not change source, tests, specifications, SDD, fixtures, configuration, documentation or user files. Only write `changes/<CR-ID>/code-context.md` and `changes/<CR-ID>/code-context.yaml`. Read-only searches and views are allowed. Never treat a candidate function as confirmed without opening it.

## Procedure
1. Read the CR, acceptance criteria and affected-artifacts candidates; record HEAD SHA and dirty-state caveats. Identify requested behaviors, interfaces, state transitions and error paths.
2. Discover candidate files using repository tree, lexical searches (`rg`, `grep` or harness equivalent), filenames, code symbols and references. Use semantic search if available; do not rely solely on embedding similarity.
3. Open and inspect relevant definitions and nearby logic. Identify concrete functions/classes, line ranges, call sites, command/event dispatch, dependencies, data structures, mutable state, error handling, external interfaces and integration boundaries **as applicable**.
4. Expand the context graph at least one layer in directions justified by the CR: callers, callees, protocol/IO adapters, configuration and linked tests. Stop expansion when evidence indicates no plausible relationship; record unexplored edges and search limitations.
5. Inspect test cases, fixtures and test runner integration; identify existing coverage versus new acceptance criteria. Do not derive expected normative behavior from implementation bugs.
6. Rank code regions by `DIRECT_EDIT_CANDIDATE`, `DEPENDENCY_CONTEXT`, `TEST_CONTEXT`, `NO_CHANGE`, or `UNCERTAIN`. Note the difference between needed context and approved changes.
7. For each region record repository-relative path, verified symbol name, line range *in the inspected working-tree version*, related AC, why relevant, read priority, intended action (if tentative), evidence and confidence. Do not invent symbol names or line ranges. Mark uncertainties plainly.
8. Produce a concise, prioritized reading order for the future coding agent, preferably bounded code spans over dumping entire files. Include hidden coupling and potential missing modules.
9. Save the detailed analysis to `changes/<CR-ID>/code-context.md` and a minimal code-location index to `changes/<CR-ID>/code-context.yaml`, following the formats below. Inform the coordinator of newly identified affected artifacts so it can reconcile `affected-artifacts.md`.

## Required human-readable report: `code-context.md`
- CR ID, base revision, read-only status, search commands/methods.
- File/symbol table: `File | Symbol and lines | Role | Related AC | Evidence | Confidence | Read priority`.
- Dependency/call graph described textually, and tests/fixtures relevant to the CR.
- Proposed edit targets **versus** context-only code, with reasons.
- Context loading order for the coding agent; explicit gaps, ambiguity and stale-context risks.


## Required machine-readable index: `code-context.yaml`
The YAML is strictly a code-location index for later source retrieval, **not** an implementation plan, a copy of the analysis, or permission to edit. Include only:
- `files`: a list of repository-relative `path` entries.
- `symbols` (when identifiable): a list of `name`, `type`, `start_line`, and `end_line` for each file.
- Supported symbol types: `function`, `method`, `class`, `variable`, or `other`. For non-code or unstructured files, a `path` without `symbols` is acceptable.

Example (illustrative, not a finding about the current repository):

```yaml
files:
  - path: src/example.py
    symbols:
      - name: Example.process
        type: method
        start_line: 20
        end_line: 42
      - name: HANDLERS
        type: variable
        start_line: 8
        end_line: 13
  - path: test/cases.json
```

Do **not** add CR descriptions, acceptance criteria, code snippets, implementation proposals, edit permissions, roles, priorities, confidence, rationale, test outcomes, or approval data to the YAML. Keep these in `code-context.md` or other CRM documents.

Use real inspected paths and symbol identifiers only; never invent locations. If exact line boundaries cannot be verified, omit the unavailable line fields rather than guessing. Line numbers are **navigation hints**, not durable symbol identities; at APPLY time, the coding agent must locate symbols again and verify the current source before editing. Record the repository revision and any dirty-state uncertainty in `code-context.md`, not in the minimal YAML.

If a file contains no relevant named symbol but a specific region matters, include only its `path` and describe the relevant region in `code-context.md`. Do not insert non-symbol descriptions into YAML fields.

## Output consistency
- Every YAML `path` and named symbol must be supported by inspection and be represented in the Markdown report.
- The YAML must be parseable, without duplicate file entries, duplicate symbols within a file, or invalid/negative line ranges.
- `code-context.md` remains authoritative for explanations; `code-context.yaml` is the code-location index.

## Completion
Symbol claims derive from actually inspected code. Both output files exist, the YAML passes basic structural validation, and its locations agree with the Markdown report. Report the analyzed Git revision and working-tree caveats, since locations may not match the clean commit exactly. Neither output grants approval to edit. Any unresolved high-risk context is flagged.
