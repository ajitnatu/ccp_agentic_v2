---
name: spec2tests
description: Create or incrementally update a project-specific unit test specification and its executable tests, using the project's test design guidelines and approved design requirements.
---

# Design to Unit Test Specification and Executable Tests

## Purpose and responsibilities

This skill is **project-agnostic**. It owns the procedure for producing and maintaining (1) a unit test specification and (2) executable unit tests. Project-specific paths, technology, protocol rules, test harness details, file names, and output formats belong **only** in the project guidelines, not in this skill.

## Project configuration

1. Locate and read `test/testgen_guidelines.md` in the repository root.
2. The guidelines must identify:
   - Authoritative requirements/specification and approved design documents.
   - Scope, test strategy, and engineering constraints.
   - Unit-test specification format, identifiers, and traceability requirements.
   - Test execution environment and test-code conventions.
   - Required output paths and formats, including how tests are executed.
3. Resolve referenced paths relative to the repository root unless the guidelines say otherwise. Check that the input files exist. If the guidelines are missing or incomplete, report the gap rather than guessing project conventions.
4. Read applicable repository-level instructions. If two authoritative sources conflict, explicitly report the discrepancy rather than silently choosing one.

## Execution mode

- **CREATE:** Produce the first complete unit test specification and corresponding test artifacts for the *authorized design scope*. Default only when the user explicitly requests initial test generation; do not overwrite existing outputs without authorization.
- **UPDATE:** Incrementally revise the existing test specification and test artifacts for an **approved change request**. The requested CR ID and explicit authorization to modify files are required. Do not equate the presence of a CR file with approval.
- If the requested mode is ambiguous, ask for clarification or stop without editing.

## Common procedure (both modes)

1. Read the project guidelines and authoritative specification/design inputs. Separate normative requirements from examples and implementation details.
2. Identify the authorized scope and acceptance criteria; list unresolved requirements or design conflicts.
3. **Stage A — Test specification:** Derive test cases from requirements and approved design, not by copying implementation behavior. Cover nominal, boundary, invalid-input/error, state-transition, and relevant integration-interface behaviors as applicable. Maintain case IDs, preconditions, inputs, steps, expected observations, cleanup, and requirement references as required by the guidelines. Review the test specification for omissions and internal contradictions **before** generating test code.
4. **Stage B — Executable tests:** Implement only test cases from the reviewed test specification. Read existing source code, fixtures, and harness definitions **only at this implementation stage** as necessary to integrate the tests. Do not let observed implementation behavior redefine normative expected results.
5. Run available checks and the specified test command when practical. Record the exact commands, results, limitations, and failures. A failing test is evidence to report, not a reason to silently weaken its expected result.
6. Ensure every implemented test maps to its test-specification case ID and every in-scope acceptance criterion is covered or explicitly marked uncovered.

## CREATE procedure

1. Verify that CREATE is authorized and check for existing output files. Do not overwrite preexisting work unexpectedly.
2. Read the entire authorized requirement/design scope, according to the review depth required by project guidelines.
3. Produce the initial unit test specification at its configured destination and review it against authoritative inputs.
4. Produce the initial executable tests, fixtures/configuration, and run instructions at configured destinations. Avoid duplicating code or artifacts owned by other skills unless the guidelines explicitly assign ownership here.
5. Validate outputs and report coverage gaps, blocked tests, and design ambiguities.

## UPDATE procedure

1. Read the approved change request and the project's CR analysis artifacts, using the locations provided by the invoking coordinator or project guidelines. At minimum, inspect the CR, affected-artifacts inventory, approved implementation plan, and relevant existing test specification/tests. Use the code-context report if provided.
2. Verify explicit APPLY/UPDATE authorization, the approved file scope, and the repository revision against which the analysis was performed. If approval, scope, or revision cannot be established, **stop before product-artifact edits**.
3. Determine which existing test cases must be retained, revised, retired, or supplemented. Distinguish files needed for context from files requiring modification.
4. First update **only approved sections** of the unit test specification. Preserve stable test-case IDs for unchanged requirements, allocate unique IDs for new cases, and document why a prior test is deprecated or modified.
5. Then update **only approved executable tests and fixtures** to match the reviewed specification. Preserve unrelated tests, test independence, and existing harness conventions. Never silently delete or weaken a regression test to make the suite pass.
6. Run CR-focused tests and relevant regression tests. Report failures, skipped checks, and coverage gaps without declaring unsupported success.
7. Check the actual changed-file list against the approved plan. If additional product files appear necessary, stop those edits and request a scope revision; do not expand scope silently.
8. Report changed paths, test-case IDs, traceability, commands/results, and any unresolved issues to the coordinator. Write project-configured CR reports if assigned.

## Completion criteria

- Test specification and executable test artifacts exist at the project-configured paths (or a legitimate UPDATE results in no change, with explanation).
- Test cases are traceable to approved requirements, the design and, for UPDATE, CR acceptance criteria.
- The executable suite corresponds to the reviewed test specification; expected results are not derived solely from implementation behavior.
- Syntax/import/environment checks and applicable tests were attempted or explicitly marked blocked, with evidence.
- All modifications are within authorized scope; no unresolved critical discrepancy is silently ignored.

## Restrictions

- Do not invent requirements or protocol behavior.
- Do not silently modify authoritative specifications, approved design documents, or production source code.
- Do not edit product artifacts in UPDATE mode during analysis or before explicit authorization.
- Do not assume a particular programming language, test framework, protocol, transport, or filenames outside the project guidelines.
- Do not claim tests passed or requirements are fully covered without evidence.
