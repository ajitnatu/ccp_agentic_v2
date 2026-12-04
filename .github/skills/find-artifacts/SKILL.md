---
name: find-artifacts
description: Read-only impact analysis for a change request. Identify all potentially affected repository artifacts, distinguish edit candidates from context-only files, and produce an evidence-based inventory without editing product files.
---

# Find affected artifacts

## Scope and input
Generic across projects. Requires `changes/<CR-ID>/request.md`, repository root, and preferably an existing baseline Git SHA. May read project instructions, specifications, design documents, source, tests, build configuration, documentation and file history. No project-specific filenames are assumed.

## Restriction
Do not create or modify any product file, design document, authoritative specification, source, executable test, configuration, or fixture. **The only permitted write** is `changes/<CR-ID>/affected-artifacts.md`. Read-only shell/search commands may be used. Do not run mutation-capable scripts. Do not infer approval to APPLY.

## Procedure
1. Read CR intent, scope, out-of-scope conditions, constraints, and AC IDs. Record repository HEAD and dirty worktree status.
2. Inspect repository tree, relevant project guidelines, documentation organization, build/test structure, and existing traceability/cross-references. Avoid relying on filename guesses alone.
3. Search from CR terminology and its synonyms. Follow referenced requirements, modules, dependencies, interfaces, generated files and linked test documents. Search beyond the first promising result; note search methods used and coverage limits.
4. Enumerate affected artifact classes: normative source/reference (usually immutable), requirements, SDD/design, code, test specification, executable tests/fixtures, interface/configuration, documentation and derived artifacts.
5. For each file/artifact classify: `EDIT_CANDIDATE`, `CONTEXT_ONLY`, `NO_CHANGE`, or `UNCERTAIN`; proposed operation `CREATE`, `UPDATE`, `DELETE`, `NONE`, or `INVESTIGATE`; evidence (path, heading, symbol, line where available, CR AC reference), reason, confidence and uncertainty.
6. Treat a file as an edit candidate only with a reasoned link to the CR. Do not interpret 'relevant to understanding' as 'requires editing'. Record possible new artifacts with suggested paths; label speculative paths explicitly.
7. Document cross-artifact dependencies and changes likely to cascade (e.g., design requirement → implementation → test-spec → executable tests). Flag missing files, unexamined formats, inaccessible source and conflicts.
8. Save only `changes/<CR-ID>/affected-artifacts.md`. Return the inventory and unresolved questions to the coordinator. Do not silently claim completeness.

## Required report format
- Header: CR ID, base Git SHA, timestamp if available, dirty-worktree notes, ANALYZE status.
- Search strategy and evidence coverage.
- Table: `Artifact | Category | Classification | Proposed action | Related AC | Evidence/reason | Confidence`.
- Cross-artifact traceability and dependencies.
- Out-of-scope/context-only confirmations.
- Unknowns, possible additional searches and handoff candidates for `find-code-context`.

## Completion
Report is useful for review, evidence-based, and file classifications are explicit. No product edits occurred. This report is **not** an approved edit plan.
